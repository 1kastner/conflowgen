from __future__ import annotations

import datetime
import logging
from collections.abc import Mapping
from copy import copy
from dataclasses import dataclass

import pandas as pd

from conflowgen.application.repositories.table_modification_repository import (
    TableModificationRepository,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.tools.time_windows import (
    get_next_period,
    get_period_start,
    get_previous_period,
)


def _warn_if_input_data_is_stale() -> None:
    # Explicitly supplied comparison data can be used without an active scenario.
    database = database_proxy.obj
    if database is None or database.is_closed():
        return

    modified_tables = TableModificationRepository.get_modified_input_tables()
    if not modified_tables:
        return

    logger = logging.getLogger("conflowgen")
    if TableModificationRepository.get_last_successful_generation() is None:
        logger.warning(
            "Cannot verify whether the container flow data matches the preview inputs: "
            "no successful tracked generation is available. The comparison will continue, "
            "but consider regenerating the container flow."
        )
    else:
        logger.warning(
            "The container flow data is out of date for this comparison. "
            "Input tables changed since generation: %s. The comparison will continue, "
            "but consider regenerating the container flow.",
            ", ".join(modified_tables),
        )


def _as_datetime_bound(value, fallback, *, end=False):
    """Use a preview's inclusive date horizon when no explicit analysis bound is given."""
    if value is not None:
        return value
    if isinstance(fallback, datetime.datetime):
        return fallback
    return datetime.datetime.combine(
        fallback, datetime.time.max if end else datetime.time.min
    )


def _extended_preview(preview, start, end):
    """Copy a preview while preserving its configuration and extending its schedule horizon."""
    extended = copy(preview)
    extended.start_date = min(preview.start_date, start.date())
    extended.end_date = max(preview.end_date, end.date())
    return extended


def _add_time_buffers(
    preview_data, analysis_data, period, preview_within, analysis_within,
    *, preview_start=None, preview_end=None, analysis_start=None, analysis_end=None,
    extend_series_tails=False, pad_preview_start=False,
):
    """Calculate neighboring periods and optionally extend continuous series tails."""
    keys = list(preview_data) + list(analysis_data)
    if not keys:
        return preview_data, analysis_data
    first = get_previous_period(period, get_period_start(period, min(keys)))
    last = get_next_period(period, get_period_start(period, max(keys)))
    end = get_next_period(period, last) - datetime.timedelta(microseconds=1)
    buffered_preview = preview_within(first, end)
    buffered_analysis = analysis_within(first, end)
    if not extend_series_tails:
        # The analyses pad one period beyond their requested bounds, so the
        # buffered queries return padding buckets outside of [first, last].
        # Drop them again so the analysis' own padding does not leak into
        # the comparison index.
        buffered_preview = {
            timestamp: value for timestamp, value in buffered_preview.items()
            if first <= timestamp <= last
        }
        buffered_analysis = {
            timestamp: value for timestamp, value in buffered_analysis.items()
            if first <= timestamp <= last
        }
    preview_data = dict(preview_data)
    analysis_data = dict(analysis_data)
    if pad_preview_start and preview_data:
        previous = get_previous_period(period, get_period_start(period, min(preview_data)))
        preview_data[previous] = buffered_preview.get(previous, 0.0)
    if extend_series_tails and preview_data and analysis_data:
        preview_first, preview_last = min(preview_data), max(preview_data)
        analysis_first, analysis_last = min(analysis_data), max(analysis_data)
        for timestamp in analysis_data:
            if timestamp < preview_first or timestamp > preview_last:
                preview_data[timestamp] = buffered_preview.get(timestamp, 0.0)
        for timestamp in preview_data:
            if timestamp < analysis_first or timestamp > analysis_last:
                analysis_data[timestamp] = buffered_analysis.get(timestamp, 0.0)
        for timestamp in buffered_preview:
            if timestamp < preview_first or timestamp > preview_last:
                preview_data[timestamp] = buffered_preview[timestamp]
        for timestamp in buffered_analysis:
            if timestamp < analysis_first or timestamp > analysis_last:
                analysis_data[timestamp] = buffered_analysis[timestamp]
    for timestamp in preview_data:
        if (
            preview_start is not None and timestamp < get_period_start(period, preview_start)
        ) or (
            preview_end is not None and timestamp > get_period_start(period, preview_end)
        ):
            preview_data[timestamp] = buffered_preview.get(timestamp, 0.0)
    for timestamp in analysis_data.keys() | buffered_analysis.keys():
        if (
            analysis_start is not None and timestamp < get_period_start(period, analysis_start)
        ) or (
            analysis_end is not None and timestamp > get_period_start(period, analysis_end)
        ):
            analysis_data[timestamp] = buffered_analysis.get(timestamp, 0.0)
    has_preview = bool(preview_data)
    has_analysis = bool(analysis_data)
    for boundary in (first, last):
        if has_preview or boundary in buffered_preview:
            preview_data[boundary] = buffered_preview.get(boundary, 0.0)
        if has_analysis or boundary in buffered_analysis:
            analysis_data[boundary] = buffered_analysis.get(boundary, 0.0)
    return preview_data, analysis_data


@dataclass(frozen=True)
class TimeSeriesComparisonData:
    """Aligned absolute values and the signed analysis-minus-preview difference."""

    #: Expected values calculated by the preview.
    preview: pd.Series
    #: Values observed in the generated data.
    analysis: pd.Series
    #: Analysis minus preview, with NaN for non-overlapping timestamps.
    difference: pd.Series

    @property
    def index(self) -> pd.Index:
        """The sorted union of the preview and analysis timestamps."""
        return self.preview.index


class AbstractTimeSeriesComparison:
    """Align two time series without scaling their values."""

    def __init__(
        self, preview_data: Mapping, analysis_data: Mapping, *, check_input_freshness: bool = False,
    ):
        """Align the supplied series.

        Database-backed comparisons enable the freshness check to log a warning if the stored container flow
        does not match the current input revisions or its freshness is unknown. The comparison proceeds regardless.
        Explicitly supplied time series do not require a database or a freshness check by default.
        """
        self.preview_data = preview_data
        self.analysis_data = analysis_data
        if check_input_freshness:
            _warn_if_input_data_is_stale()

    @staticmethod
    def _as_series(data: Mapping, name: str) -> pd.Series:
        if not isinstance(data, Mapping):
            raise TypeError(f"{name} data must be a mapping.")
        items = list(data.items())
        index = [key for key, _ in items]
        if len(index) != len(set(index)):
            raise ValueError(f"{name} data contains duplicate time keys.")
        if not items:
            return pd.Series(dtype="float64", name=name)
        try:
            values = pd.to_numeric(
                pd.Series([value for _, value in items], index=index, name=name),
                errors="raise",
            ).astype("float64")
        except (TypeError, ValueError) as error:
            raise TypeError(f"{name} data values must be numeric.") from error
        return values.sort_index()

    def get_comparison(self) -> TimeSeriesComparisonData:
        """
        Return both series on their sorted union of timestamps; absent values remain NaN.

        Returns:
            TimeSeriesComparisonData: The aligned preview and analysis values and their signed difference.
        """
        preview = self._as_series(self.preview_data, "preview")
        analysis = self._as_series(self.analysis_data, "analysis")
        try:
            index = preview.index.union(analysis.index).sort_values()
        except TypeError as error:
            raise TypeError("Preview and analysis time keys must be mutually sortable and use the same key type.") from error
        preview = preview.reindex(index)
        analysis = analysis.reindex(index)
        return TimeSeriesComparisonData(
            preview=preview,
            analysis=analysis,
            difference=analysis - preview,
        )
