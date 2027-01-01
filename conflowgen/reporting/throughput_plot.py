from __future__ import annotations

import datetime
import statistics
from collections.abc import Mapping
from typing import TypeVar

import matplotlib.axes
import matplotlib.pyplot as plt
import pandas as pd

from conflowgen.reporting.no_data_plot import no_data_text

_DateT = TypeVar("_DateT", bound=datetime.date)

_PERIOD_Y_LABELS = {
    "hour": "hourly",
    "day": "daily",
    "week": "weekly",
    "month": "monthly",
}


def plot_throughput(
    throughput: Mapping[_DateT, float],
    period: str,
    series_label: str,
    unit: str,
    ax: matplotlib.axes.Axes | None = None,
    figsize: tuple[float, float] | None = None,
) -> matplotlib.axes.Axes:
    """Plot throughput and the mean of the displayed values."""
    if ax is None:
        _, ax = plt.subplots(figsize=figsize)

    if throughput:
        pd.Series(throughput).plot(ax=ax, label=series_label, color="tab:blue")
        average = statistics.mean(throughput.values())
        ax.axhline(
            average,
            color="tab:orange",
            linestyle="--",
            label=f"Average ({average:.1f} {unit})",
        )
        ax.legend(loc="upper center")
    else:
        no_data_text(ax)

    ax.tick_params(axis="x", labelrotation=45)
    ax.set_xlabel("Date")
    unit_label = "Number of boxes" if unit == "boxes" else unit
    period_label = _PERIOD_Y_LABELS.get(period)
    ax.set_ylabel(f"{unit_label} ({period_label} count)" if period_label else unit_label)
    return ax
