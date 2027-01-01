from __future__ import annotations

import datetime
import logging
from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from conflowgen.application.repositories.table_modification_repository import (
    TableModificationRepository,
)
from conflowgen.domain_models.base_model import database_proxy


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
