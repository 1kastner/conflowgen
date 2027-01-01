from __future__ import annotations

from conflowgen.analyses.yard_capacity_analysis import YardCapacityAnalysis
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .yard_capacity_comparison import YardCapacityComparison


class YardCapacityComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare the hourly used yard capacity in TEU."""

    title = "Yard capacity comparison"
    value_label = "TEU"
    description = (
        "Compares estimated and generated hourly yard occupancy in TEU, with smoothed peaks by default. "
        "The preview is based on scheduled container flows and estimated dwell times. "
        "Outside each occupancy series, the comparison includes recalculated preview occupancy or zero."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return YardCapacityComparison(
            YardCapacityPreview(self.start_date, self.end_date), YardCapacityAnalysis(),
        )
