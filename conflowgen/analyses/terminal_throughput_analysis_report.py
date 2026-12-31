from __future__ import annotations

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
    and expressed in the selected unit (TEU by default).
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
                The unit to report: "teu" (default) or "containers".

        Returns:
            The report in text format.
        """
        start_date = kwargs.pop("start_date", None)
        end_date = kwargs.pop("end_date", None)
        period = kwargs.pop("period", "day")
        unit = kwargs.pop("unit", "teu")
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        if unit not in ("containers", "teu"):
            raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")

        comparison = self.analysis.get_throughput_comparison(
            period=period, start_date=start_date, end_date=end_date
        )
        period_unit = _PERIOD_UNIT_LABELS.get(period, period)

        def _get_value(area):
            return getattr(area, unit)

        report = "\n"
        report += f"                                     (reported in {unit} per {period_unit})\n"
        quayside_total = _get_value(comparison.quayside.inbound) + _get_value(comparison.quayside.outbound)
        yard_total = sum(
            _get_value(getattr(comparison.yard, category))
            for category in ("import_flow", "export_flow", "transshipment_flow", "undefined")
        )
        truck_total = (
            _get_value(comparison.truck_gate.inbound) + _get_value(comparison.truck_gate.outbound)
        )
        rail_total = (
            _get_value(comparison.rail_gate.inbound) + _get_value(comparison.rail_gate.outbound)
        )
        report += f"quayside:    {quayside_total:>10.1f}\n"
        report += f"yard:        {yard_total:>10.1f}\n"
        report += f"truck gate:  {truck_total:>10.1f}\n"
        report += f"rail gate:   {rail_total:>10.1f}\n"
        report += "(scaled from scenario totals, rounding errors might exist)\n"

        return report

    def get_report_as_graph(self, **kwargs) -> matplotlib.axis.Axis:
        """Return a stacked horizontal bar chart in the selected unit."""

        start_date = kwargs.pop("start_date", None)
        end_date = kwargs.pop("end_date", None)
        period = kwargs.pop("period", "day")
        unit = kwargs.pop("unit", "teu")
        ax = kwargs.pop("ax", None)
        figsize = kwargs.pop("figsize", None)
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )
        if unit not in ("containers", "teu"):
            raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")

        comparison = self.analysis.get_throughput_comparison(
            period=period, start_date=start_date, end_date=end_date
        )
        period_label = scaling.get_period_label(period)
        areas = ["Quayside", "Yard", "Truck gate", "Rail gate"]

        def value(area):
            return getattr(area, unit)

        categories = [
            ("Inbound", [
                value(comparison.quayside.inbound), 0.0,
                value(comparison.truck_gate.inbound), value(comparison.rail_gate.inbound),
            ]),
            ("Outbound", [
                value(comparison.quayside.outbound), 0.0,
                value(comparison.truck_gate.outbound), value(comparison.rail_gate.outbound),
            ]),
            ("Import", [
                0.0, value(comparison.yard.import_flow), 0.0, 0.0,
            ]),
            ("Export", [
                0.0, value(comparison.yard.export_flow), 0.0, 0.0,
            ]),
            ("Transshipment", [
                0.0, value(comparison.yard.transshipment_flow), 0.0, 0.0,
            ]),
            ("Undefined", [
                0.0, value(comparison.yard.undefined), 0.0, 0.0,
            ]),
        ]

        if ax is None:
            _fig, ax = plt.subplots(figsize=figsize or (10, 6))

        y = np.arange(len(areas))
        left = np.zeros(len(areas))
        bars = []
        for label, values in categories:
            values_array = np.asarray(values, dtype=float)
            container = ax.barh(y, values_array, left=left, label=label)
            bars.append(container)
            left += values_array

        ax.set_xlabel(f"Throughput ({unit}) per {scaling.get_period_unit_label(period)}")
        ax.set_ylabel("Terminal area")
        ax.set_title(f"{self.plot_title} ({period_label})")
        ax.set_yticks(y)
        ax.set_yticklabels(areas)
        ax.invert_yaxis()
        ax.legend()
        for bar_group in bars:
            labels = [
                f"{patch.get_width():.1f}" if patch.get_width() > 0 else ""
                for patch in bar_group.patches
            ]
            ax.bar_label(bar_group, labels=labels, label_type="center", padding=2)

        return ax
