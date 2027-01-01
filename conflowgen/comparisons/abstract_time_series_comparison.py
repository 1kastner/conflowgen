from __future__ import annotations

import datetime
from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd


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

    def __init__(self, preview_data: Mapping, analysis_data: Mapping):
        self.preview_data = preview_data
        self.analysis_data = analysis_data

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
