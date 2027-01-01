from __future__ import annotations

import matplotlib.dates
import matplotlib.figure
import matplotlib.pyplot as plt
import pandas as pd

from conflowgen.analyses.yard_capacity_analysis import YardCapacityAnalysis
from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview
from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview
from conflowgen.reporting import AbstractReportWithMatplotlib

from .abstract_time_series_comparison import AbstractTimeSeriesComparison
from .time_series_comparisons import (
    QuaySideThroughputComparison,
    RailGateThroughputComparison,
    TruckGateThroughputComparison,
    YardCapacityComparison,
    YardThroughputComparison,
)


class AbstractTimeSeriesComparisonReport(AbstractReportWithMatplotlib):
    """Report a time-series comparison, optionally constructed from the selected database."""

    title = "Time-series comparison"
    value_label = "Value"
    description = ""

    def __init__(self, comparison: AbstractTimeSeriesComparison | None = None):
        # Explicit comparisons are also supported without an active database.
        self.comparison = comparison
        if comparison is None:
            super().__init__()

    @property
    def report_description(self) -> str:
        description = self.description
        if self.comparison is None:
            description += (
                f" Scenario: {self.start_date} to {self.end_date}. The preview is reconstructed"
                " from the currently stored schedules and input distributions; it is not a historical snapshot."
            )
        return description + (
            " The lower graph shows analysis minus preview. Missing time buckets are not interpreted as zero;"
            " the difference is only calculated for matching timestamps."
        )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        raise NotImplementedError("Provide a comparison or use a concrete comparison report.")

    def _get_comparison(self) -> AbstractTimeSeriesComparison:
        if self.comparison is not None:
            return self.comparison
        return self._create_comparison()

    def get_text(self) -> str:
        data = self._get_comparison().get_comparison()
        overlap = data.difference.dropna()
        if overlap.empty:
            return f"{self.title}: no overlapping timestamps."
        return (
            f"{self.title}: {len(overlap)} comparable time buckets; "
            f"mean signed difference (analysis - preview): {overlap.mean():.2f}."
        )

    def get_figure(self) -> matplotlib.figure.Figure:
        data = self._get_comparison().get_comparison()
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
        if data.difference.dropna().empty:
            axes[1].text(
                0.5, 0.5, "No overlapping time buckets",
                transform=axes[1].transAxes, ha="center", va="center",
            )
        if isinstance(data.index, pd.DatetimeIndex):
            locator = matplotlib.dates.AutoDateLocator()
            axes[1].xaxis.set_major_locator(locator)
            axes[1].xaxis.set_major_formatter(matplotlib.dates.ConciseDateFormatter(locator))
        figure.tight_layout()
        return figure

    def get_report_as_text(self, **kwargs) -> str:
        """Return the summary of the aligned time series."""
        if kwargs:
            raise TypeError("Comparison report filters must be set on the comparison.")
        return self.get_text()

    def get_report_as_graph(self, **kwargs) -> matplotlib.figure.Figure:
        """Return both series and their signed difference as a single figure."""
        if kwargs:
            raise TypeError("Comparison report filters must be set on the comparison.")
        return self.get_figure()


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


class YardCapacityComparisonReport(AbstractTimeSeriesComparisonReport):
    """Compare the hourly used yard capacity in TEU."""

    title = "Yard capacity comparison"
    value_label = "TEU"
    description = (
        "Compares estimated and generated hourly yard occupancy in TEU, with smoothed peaks by default. "
        "The preview is based on scheduled container flows and estimated dwell times."
    )

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        return YardCapacityComparison(
            YardCapacityPreview(self.start_date, self.end_date), YardCapacityAnalysis(),
        )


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
