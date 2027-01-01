from __future__ import annotations

from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .quay_side_throughput_comparison import QuaySideThroughputComparison


class QuaySideThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare quay-side container movements."""

    title = "Quay-side throughput comparison"
    value_label = "Containers"
    description = (
        "Compares quay-side container movements (daily by default), including inbound and outbound vessel movements."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return QuaySideThroughputComparison(QuaySideThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
