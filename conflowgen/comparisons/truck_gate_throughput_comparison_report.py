from __future__ import annotations

from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .truck_gate_throughput_comparison import TruckGateThroughputComparison


class TruckGateThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare hourly truck gate throughput across the scenario."""

    title = "Truck-gate throughput comparison"
    value_label = "Trucks"
    description = (
        "Compares hourly truck arrivals across the complete scenario. "
        "The preview estimates arrivals using the recurring weekly truck arrival distribution."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return TruckGateThroughputComparison(TruckGateThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
