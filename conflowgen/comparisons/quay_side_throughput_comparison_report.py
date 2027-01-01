from __future__ import annotations

from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .quay_side_throughput_comparison import QuaySideThroughputComparison


class QuaySideThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare quayside container moves."""

    title = "Quayside throughput comparison"
    value_label = "Containers"
    description = (
        "Compares quayside container moves (daily by default), including inbound (discharging) and outbound (loading) moves."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return QuaySideThroughputComparison(QuaySideThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
