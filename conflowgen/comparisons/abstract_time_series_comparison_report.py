from __future__ import annotations

import matplotlib.dates
import matplotlib.figure
import matplotlib.pyplot as plt
import pandas as pd

from conflowgen.reporting import AbstractReportWithMatplotlib
from conflowgen.reporting.no_data_plot import no_data_graph

from .abstract_time_series_comparison import AbstractTimeSeriesComparison


class AbstractTimeSeriesComparisonReport(AbstractReportWithMatplotlib):
    """Report a time-series comparison, optionally constructed from the selected database."""

    title = "Time-series comparison"
    value_label = "Value"
    description = ""

    def __init__(self, comparison: AbstractTimeSeriesComparison | None = None):
        """
        Args:
            comparison: A preconfigured comparison. If omitted, the report constructs a comparison using the
                selected database and the stored scenario properties.
        """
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
                " from the currently stored schedules and input distributions."
            )
        return description + " The lower graph shows analysis minus preview."

    def _create_comparison(self) -> AbstractTimeSeriesComparison:
        raise NotImplementedError("Provide a comparison or use a concrete comparison report.")

    def _get_comparison(self) -> AbstractTimeSeriesComparison:
        if self.comparison is not None:
            return self.comparison
        return self._create_comparison()

    def get_text(self) -> str:
        data = self._get_comparison().get_comparison()
        if data.preview.dropna().empty and data.analysis.dropna().empty:
            return f"{self.title}: No data."
        overlap = data.difference.dropna()
        if overlap.empty:
            return f"{self.title}: no overlapping timestamps."
        return (
            f"{self.title}: {len(overlap)} comparable time buckets; "
            f"mean signed difference (analysis - preview): {overlap.mean():.2f}."
        )

    def get_figure(self) -> matplotlib.figure.Figure:
        data = self._get_comparison().get_comparison()
        if data.preview.dropna().empty and data.analysis.dropna().empty:
            figure, ax = no_data_graph()
            ax.set_title(self.title)
            figure.tight_layout()
            return figure
        figure, axes = plt.subplots(nrows=2, sharex=True)
        axes[0].plot(data.index, data.preview, label="Preview", linewidth=2.5)
        axes[0].plot(data.index, data.analysis, label="Analysis", linestyle="--", linewidth=1.5)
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
