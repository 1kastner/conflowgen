from __future__ import annotations

from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .rail_gate_throughput_comparison import RailGateThroughputComparison


class RailGateThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare rail gate throughput in TEU."""

    title = "Rail-gate throughput comparison"
    value_label = "TEU"
    description = (
        "Compares daily rail gate throughput in TEU. The preview assumes balanced inbound and outbound container flows."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return RailGateThroughputComparison(RailGateThroughputPreview(
            self.start_date, self.end_date, self.transportation_buffer,
        ))
