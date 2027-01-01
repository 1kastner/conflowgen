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
        "Compares yard container moves (daily by default). "
        "The preview estimates scheduled inbound flows and truck-delivered exports using dwell-time and "
        "truck-arrival distributions. Both series use the same displayed time periods."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return YardThroughputComparison(YardThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
