from __future__ import annotations

import matplotlib.axes
import matplotlib.pyplot as plt
import numpy as np

from conflowgen.descriptive_datatypes import TerminalThroughputAnalysisResult
from conflowgen.tools import scaling


def validate_throughput_unit(unit: str) -> None:
    """Validate the unit used by terminal throughput reports."""
    if unit not in ("containers", "teu"):
        raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")


def plot_terminal_throughput(
    comparison: TerminalThroughputAnalysisResult,
    period: str,
    unit: str,
    title: str,
    ax: matplotlib.axes.Axes | None = None,
    figsize: tuple[float, float] | None = None,
) -> matplotlib.axes.Axes:
    """Plot directional and yard-flow throughput as stacked horizontal bars."""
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
        ("Import", [0.0, value(comparison.yard.import_flow), 0.0, 0.0]),
        ("Export", [0.0, value(comparison.yard.export_flow), 0.0, 0.0]),
        ("Transshipment", [0.0, value(comparison.yard.transshipment_flow), 0.0, 0.0]),
        ("Undefined", [0.0, value(comparison.yard.undefined), 0.0, 0.0]),
    ]

    if ax is None:
        _, ax = plt.subplots(figsize=figsize or (10, 6))

    y = np.arange(4)
    left = np.zeros(4)
    for label, values in categories:
        values_array = np.asarray(values, dtype=float)
        bars = ax.barh(y, values_array, left=left, label=label)
        left += values_array
        labels = [f"{patch.get_width():.1f}" if patch.get_width() > 0 else "" for patch in bars.patches]
        ax.bar_label(bars, labels=labels, label_type="center", padding=2)

    ax.set_xlabel(f"Throughput ({unit}) per {period}")
    ax.set_ylabel("Terminal area")
    ax.set_title(f"{title} ({scaling.get_period_label(period)})")
    ax.set_yticks(y)
    ax.set_yticklabels(["Quayside", "Yard", "Truck gate", "Rail gate"])
    ax.invert_yaxis()
    ax.legend()
    return ax
