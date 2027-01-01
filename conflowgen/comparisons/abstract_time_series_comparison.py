from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class TimeSeriesComparisonData:
    """Aligned absolute values and the signed analysis-minus-preview difference."""

    preview: pd.Series
    analysis: pd.Series
    difference: pd.Series

    @property
    def index(self) -> pd.Index:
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
        if not data:
            return pd.Series(dtype="float64", name=name)
        series = pd.Series(dict(data), dtype="float64", name=name)
        if not series.index.is_unique:
            raise ValueError(f"{name} data contains duplicate time keys.")
        return series.sort_index()

    def get_comparison(self) -> TimeSeriesComparisonData:
        """Return both series on their sorted union of timestamps; absent values remain NaN."""
        preview = self._as_series(self.preview_data, "preview")
        analysis = self._as_series(self.analysis_data, "analysis")
        index = preview.index.union(analysis.index).sort_values()
        preview = preview.reindex(index)
        analysis = analysis.reindex(index)
        return TimeSeriesComparisonData(
            preview=preview,
            analysis=analysis,
            difference=analysis - preview,
        )
