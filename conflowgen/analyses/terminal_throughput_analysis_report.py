from __future__ import annotations

import datetime

import matplotlib.axis
import matplotlib.pyplot as plt
import numpy as np

from conflowgen.analyses.terminal_throughput_analysis import (
    TerminalThroughputAnalysis,
)
from conflowgen.reporting import AbstractReportWithMatplotlib
from conflowgen.tools import scaling

_PERIOD_UNIT_LABELS = {
    "day": "day",
    "week": "week",
    "month": "month",
    "year": "year",
}


class TerminalThroughputAnalysisReport(AbstractReportWithMatplotlib):
    """
    This analysis report compares the throughput of the four main terminal areas
    (quayside, yard, truck gate, rail gate) as bar plots.
    The throughput can be scaled to daily, weekly, monthly, or annual statistics
    and is expressed in both containers and TEU.
    """

    report_description = """
    Compare the throughput of the quayside, yard, truck gate, and rail gate.
    The throughput is scaled to the selected period (daily, weekly, monthly, or annual)
    and expressed in both containers and TEU.
    """

    plot_title = "Terminal throughput comparison"

    def __init__(self):
        super().__init__()
        self.analysis = TerminalThroughputAnalysis()

    def get_report_as_text(self, **kwargs) -> str:
        """
        Keyword Args:
            start_date (datetime.datetime):
                Only include containers that arrive after the given start time.
            end_date (datetime.datetime):
                Only include containers that depart before the given end time.
            period (str):
                The target period for scaling: "day" (default), "week", "month", or "year".
            unit (str):
                The unit to report: "containers" (default) or "teu".

        Returns:
            The report in text format.
        """
        start_date = kwargs.pop("start_date", None)
        end_date = kwargs.pop("end_date", None)
        period = kwargs.pop("period", "day")
        unit = kwargs.pop("unit", "containers")
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        if unit not in ("containers", "teu"):
            raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")

        comparison = self.analysis.get_throughput_comparison(
            period=period, start_date=start_date, end_date=end_date
        )
        period_label = scaling.get_period_label(period)
        period_unit = _PERIOD_UNIT_LABELS.get(period, period)

        def _get_value(area):
            return getattr(area, unit)

        report = "\n"
        report += f"                                     (reported in {unit} per {period_unit})\n"
        report += f"quayside:    {_get_value(comparison.quayside):>10.1f}\n"
        report += f"yard:        {_get_value(comparison.yard):>10.1f}\n"
        report += f"truck gate:  {_get_value(comparison.truck_gate):>10.1f}\n"
        report += f"rail gate:   {_get_value(comparison.rail_gate):>10.1f}\n"
        report += "(scaled from scenario totals, rounding errors might exist)\n"

        return report

    def get_report_as_graph(self, **kwargs) -> matplotlib.axis.Axis:
        """
        The report as a graph is represented as a grouped bar chart.

        Keyword Args:
            start_date (datetime.datetime):
                Only include containers that arrive after the given start time.
            end_date (datetime.datetime):
                Only include containers that depart before the given end time.
            period (str):
                The target period for scaling: "day" (default), "week", "month", or "year".
            ax (matplotlib.axis.Axis):
                Which matplotlib axis to plot on.
            figsize (tuple[float, float] | None):
                The size of the figure in inches (width, height). Only used when ``ax`` is not provided.

        Returns:
             The matplotlib axis of the bar chart.
        """
        start_date = kwargs.pop("start_date", None)
        end_date = kwargs.pop("end_date", None)
        period = kwargs.pop("period", "day")
        ax = kwargs.pop("ax", None)
        figsize = kwargs.pop("figsize", None)
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        comparison = self.analysis.get_throughput_comparison(
            period=period, start_date=start_date, end_date=end_date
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

        x = np.arange(len(areas))
        width = 0.35

        bars_containers = ax.bar(
            x - width / 2, container_values, width, label="Containers", color="tab:blue"
        )
        bars_teu = ax.bar(
            x + width / 2, teu_values, width, label="TEU", color="tab:orange"
        )

        ax.set_xlabel("Terminal area")
        ax.set_ylabel(f"Throughput {scaling.get_period_unit_label(period)}")
        ax.set_title(f"{self.plot_title} ({period_label})")
        ax.set_xticks(x)
        ax.set_xticklabels(areas)
        ax.legend()

        # Add value labels on bars
        ax.bar_label(bars_containers, fmt="%.1f")
        ax.bar_label(bars_teu, fmt="%.1f")

        return ax
