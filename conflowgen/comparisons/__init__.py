from collections.abc import Iterable

from conflowgen.reporting import AbstractReport

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    TimeSeriesComparisonData,
)
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .quay_side_throughput_comparison import QuaySideThroughputComparison
from .quay_side_throughput_comparison_report import QuaySideThroughputComparisonReport
from .rail_gate_throughput_comparison import RailGateThroughputComparison
from .rail_gate_throughput_comparison_report import RailGateThroughputComparisonReport
from .truck_gate_throughput_comparison import TruckGateThroughputComparison
from .truck_gate_throughput_comparison_report import TruckGateThroughputComparisonReport
from .yard_capacity_comparison import YardCapacityComparison
from .yard_capacity_comparison_report import YardCapacityComparisonReport
from .yard_throughput_comparison import YardThroughputComparison
from .yard_throughput_comparison_report import YardThroughputComparisonReport

__all__ = [
    "AbstractTimeSeriesComparison",
    "AbstractTimeSeriesComparisonReport",
    "TimeSeriesComparisonData",
    "QuaySideThroughputComparison",
    "QuaySideThroughputComparisonReport",
    "TruckGateThroughputComparison",
    "TruckGateThroughputComparisonReport",
    "RailGateThroughputComparison",
    "RailGateThroughputComparisonReport",
    "YardCapacityComparison",
    "YardCapacityComparisonReport",
    "YardThroughputComparison",
    "YardThroughputComparisonReport",
]

# Like the preview and analysis report registries, these classes can be instantiated without arguments.
reports: Iterable[type[AbstractReport]] = [
    QuaySideThroughputComparisonReport,
    TruckGateThroughputComparisonReport,
    RailGateThroughputComparisonReport,
    YardCapacityComparisonReport,
    YardThroughputComparisonReport,
]
