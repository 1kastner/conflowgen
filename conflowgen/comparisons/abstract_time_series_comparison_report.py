from __future__ import annotations

import matplotlib.pyplot as plt

from .abstract_time_series_comparison import AbstractTimeSeriesComparison


class AbstractTimeSeriesComparisonReport:
    """Create a two-panel Matplotlib figure for a time-series comparison."""

    title = "Time-series comparison"
    value_label = "Value"

    def __init__(self, comparison: AbstractTimeSeriesComparison):
        self.comparison = comparison

    def get_text(self) -> str:
        data = self.comparison.get_comparison()
        overlap = data.difference.dropna()
        if overlap.empty:
            return f"{self.title}: no overlapping timestamps."
        return (
            f"{self.title}: {len(overlap)} comparable time buckets; "
            f"mean signed difference (analysis - preview): {overlap.mean():.2f}."
        )

    def get_figure(self):
        data = self.comparison.get_comparison()
        figure, axes = plt.subplots(nrows=2, sharex=True)
        axes[0].plot(data.index, data.preview, label="Preview")
        axes[0].plot(data.index, data.analysis, label="Analysis")
        axes[0].set_ylabel(self.value_label)
        axes[0].set_title(self.title)
        axes[0].legend()
        axes[1].plot(data.index, data.difference, label="Analysis - Preview")
        axes[1].axhline(0, linewidth=0.8)
        axes[1].set_ylabel(f"Difference ({self.value_label})")
        axes[1].set_xlabel("Time")
        axes[1].legend()
        figure.tight_layout()
        return figure


class QuaySideThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    title = "Quay-side throughput comparison"
    value_label = "Containers"


class TruckGateThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    title = "Truck-gate throughput comparison"
    value_label = "Trucks"


class RailGateThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    title = "Rail-gate throughput comparison"
    value_label = "TEU"


class YardCapacityComparisonReport(AbstractTimeSeriesComparisonReport):
    title = "Yard capacity comparison"
    value_label = "TEU"


class YardThroughputComparisonReport(AbstractTimeSeriesComparisonReport):
    title = "Yard throughput comparison"
    value_label = "Containers"
