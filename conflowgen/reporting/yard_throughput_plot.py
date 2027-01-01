from __future__ import annotations

import datetime
import statistics
from collections.abc import Mapping

import matplotlib.axes
import matplotlib.pyplot as plt
import pandas as pd

from conflowgen.reporting.no_data_plot import no_data_text

_PERIOD_Y_LABELS = {
    "day": "Number of boxes (daily count)",
    "week": "Number of boxes (weekly count)",
    "month": "Number of boxes (monthly count)",
}


def plot_yard_throughput(
    throughput: Mapping[datetime.datetime, float],
    period: str,
    series_label: str,
    ax: matplotlib.axes.Axes | None = None,
    figsize: tuple[float, float] | None = None,
) -> matplotlib.axes.Axes:
    """Plot yard throughput and the mean of the displayed values."""
    if ax is None:
        _, ax = plt.subplots(figsize=figsize)

    if throughput:
        pd.Series(throughput).plot(ax=ax, label=series_label, color="tab:blue")
        average = statistics.mean(throughput.values())
        ax.axhline(
            average,
            color="tab:orange",
            linestyle="--",
            label=f"Average ({average:.1f} boxes)",
        )
        ax.legend(loc="upper center")
    else:
        no_data_text(ax)

    ax.tick_params(axis="x", labelrotation=45)
    ax.set_xlabel("Date")
    ax.set_ylabel(_PERIOD_Y_LABELS.get(period, "Number of boxes"))
    return ax
