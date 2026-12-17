from __future__ import annotations

from typing import Optional, Tuple

import matplotlib.axes
import matplotlib.figure
from matplotlib import pyplot as plt


def no_data_graph() -> tuple[matplotlib.figure.Figure, matplotlib.axes.Axes]:
    fig, ax = plt.subplots()
    no_data_text(ax)
    return fig, ax


def no_data_text(ax: matplotlib.axes.Axes | None = None) -> matplotlib.axes.Axes:
    if ax is None:
        ax = plt.gca()
    ax.text(0.1, 0.1, "No data")
    return ax
