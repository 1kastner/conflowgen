from collections.abc import Iterable

from conflowgen.reporting import AbstractReport

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    TimeSeriesComparisonData,
)
from .abstract_time_series_comparison_report import (
    AbstractTimeSeriesComparisonReport,
    QuaySideThroughputComparisonReport,
    RailGateThroughputComparisonReport,
    TruckGateThroughputComparisonReport,
    YardCapacityComparisonReport,
    YardThroughputComparisonReport,
)
from .time_series_comparisons import (
    QuaySideThroughputComparison,
    RailGateThroughputComparison,
    TruckGateThroughputComparison,
    YardCapacityComparison,
    YardThroughputComparison,
)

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
