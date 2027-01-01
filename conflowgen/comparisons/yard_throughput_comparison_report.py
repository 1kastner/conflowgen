from __future__ import annotations

from conflowgen.previews.yard_throughput_preview import YardThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .yard_throughput_comparison import YardThroughputComparison


class YardThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare yard throughput in containers."""

    title = "Yard throughput comparison"
    value_label = "Containers"
    description = (
        "Compares yard container movements (daily by default). "
        "The preview considers scheduled vehicle arrivals, but not unscheduled truck deliveries and pickups."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return YardThroughputComparison(YardThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
