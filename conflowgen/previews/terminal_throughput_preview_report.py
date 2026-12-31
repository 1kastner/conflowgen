from __future__ import annotations

import matplotlib.axis
import matplotlib.pyplot as plt
import numpy as np

from conflowgen.descriptive_datatypes import TerminalThroughputComparison
from conflowgen.previews.terminal_throughput_preview import TerminalThroughputPreview
from conflowgen.reporting import AbstractReportWithMatplotlib
from conflowgen.tools import scaling


class TerminalThroughputPreviewReport(AbstractReportWithMatplotlib):
    """
    This preview report compares the estimated throughput of the four main terminal areas
    (quayside, yard, truck gate, rail gate) as bar plots.
    The throughput can be scaled to daily, weekly, monthly, or annual statistics
    and is expressed in both containers and TEU.
    """

    report_description = """
    Preview the throughput of the quayside, yard, truck gate, and rail gate.
    The throughput is scaled to the selected period (daily, weekly, monthly, or annual)
    and expressed in both containers and TEU.
    The estimate is based on the schedules and input distributions.
    """

    plot_title = "Terminal throughput preview"

    def __init__(self):
        super().__init__()
        assert self.start_date is not None
        assert self.end_date is not None
        assert self.transportation_buffer is not None
        self.preview = TerminalThroughputPreview(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )

    def _get_updated_preview(self) -> TerminalThroughputPreview:
        assert self.start_date is not None
        assert self.end_date is not None
        assert self.transportation_buffer is not None
        self.preview.update(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )
        return self.preview

    def hypothesize_with_mode_of_transport_distribution(self, mode_of_transport_distribution):
        self.preview.hypothesize_with_mode_of_transport_distribution(
            mode_of_transport_distribution
        )

    def get_report_as_text(self, **kwargs) -> str:
        """
        Keyword Args:
            period (str):
                The target period for scaling: "day" (default), "week", "month", or "year".
            unit (str):
                The unit to report: "containers" (default) or "teu".

        Returns:
            The report in text format.
        """
        period = kwargs.pop("period", "day")
        unit = kwargs.pop("unit", "containers")
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        if unit not in ("containers", "teu"):
            raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")

        comparison = self._get_updated_preview().get_throughput_comparison(period=period)
        period_label = scaling.get_period_label(period)

        def _get_value(area):
            return getattr(area, unit)

        report = "\n"
        report += f"                                     (reported in {unit} per {period_label.removesuffix('ly')})\n"
        report += f"quayside:    {_get_value(comparison.quayside):>10.1f}\n"
        report += f"yard:        {_get_value(comparison.yard):>10.1f}\n"
        report += f"truck gate:  {_get_value(comparison.truck_gate):>10.1f}\n"
        report += f"rail gate:   {_get_value(comparison.rail_gate):>10.1f}\n"
        report += "(estimated from schedules and distributions, rounding errors might exist)\n"

        return report

    def get_report_as_graph(self, **kwargs) -> matplotlib.axis.Axis:
        """
        The report as a graph is represented as a grouped horizontal bar chart.

        Keyword Args:
            period (str):
                The target period for scaling: "day" (default), "week", "month", or "year".
            ax (matplotlib.axis.Axis):
                Which matplotlib axis to plot on.
            figsize (tuple[float, float] | None):
                The size of the figure in inches (width, height). Only used when ``ax`` is not provided.

        Returns:
             The matplotlib axis of the bar chart.
        """
        period = kwargs.pop("period", "day")
        ax = kwargs.pop("ax", None)
        figsize = kwargs.pop("figsize", None)
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        comparison: TerminalThroughputComparison = (
            self._get_updated_preview().get_throughput_comparison(period=period)
        )
        period_label = scaling.get_period_label(period)

        areas = ["Quayside", "Yard", "Truck gate", "Rail gate"]
        container_values = [
            comparison.quayside.containers,
            comparison.yard.containers,
            comparison.truck_gate.containers,
            comparison.rail_gate.containers,
        ]
        teu_values = [
            comparison.quayside.teu,
            comparison.yard.teu,
            comparison.truck_gate.teu,
            comparison.rail_gate.teu,
        ]

        if ax is None:
            if figsize is not None:
                _fig, ax = plt.subplots(figsize=figsize)
            else:
                _fig, ax = plt.subplots(figsize=(10, 6))

        y = np.arange(len(areas))
        height = 0.35

        bars_containers = ax.barh(
            y - height / 2, container_values, height, label="Containers", color="tab:blue"
        )
        bars_teu = ax.barh(
            y + height / 2, teu_values, height, label="TEU", color="tab:orange"
        )

        ax.set_xlabel(f"Throughput {scaling.get_period_unit_label(period)}")
        ax.set_ylabel("Terminal area")
        ax.set_title(f"{self.plot_title} ({period_label})")
        ax.set_yticks(y)
        ax.set_yticklabels(areas)
        ax.invert_yaxis()
        ax.legend()

        # Add value labels on bars
        ax.bar_label(bars_containers, fmt="%.1f")
        ax.bar_label(bars_teu, fmt="%.1f")

        return ax
