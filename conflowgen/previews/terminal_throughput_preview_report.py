from __future__ import annotations

import matplotlib.axes

from conflowgen.previews.terminal_throughput_preview import TerminalThroughputPreview
from conflowgen.reporting import AbstractReportWithMatplotlib
from conflowgen.reporting.terminal_throughput_plot import (
    plot_terminal_throughput,
    validate_throughput_unit,
)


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
    and expressed in the selected unit. Yard-flow categories are estimated from the
    transport-mode distribution, assuming container length is independent of mode.
    Gate outbound estimates are calculated separately and may not match those categories.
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

        validate_throughput_unit(unit)

        comparison = self._get_updated_preview().get_throughput_comparison(period=period)

        def _get_value(area):
            return getattr(area, unit)

        report = "\n"
        report += f"                                     (reported in {unit} per {period})\n"
        report += f"quayside:    {_get_value(comparison.quayside):>10.1f}\n"
        report += f"yard:        {_get_value(comparison.yard):>10.1f}\n"
        report += f"truck gate:  {_get_value(comparison.truck_gate):>10.1f}\n"
        report += f"rail gate:   {_get_value(comparison.rail_gate):>10.1f}\n"
        report += "(estimated from schedules and distributions, rounding errors might exist)\n"

        return report

    def get_report_as_graph(self, **kwargs) -> matplotlib.axes.Axes:
        """
        The report as a graph is represented as a stacked horizontal bar chart.

        Keyword Args:
            period (str):
                The target period for scaling: "day" (default), "week", "month", or "year".
            unit (str):
                The unit to report: "teu" (default) or "containers".
            ax (matplotlib.axes.Axes):
                Which matplotlib axis to plot on.
            figsize (tuple[float, float] | None):
                The size of the figure in inches (width, height). Only used when ``ax`` is not provided.

        Returns:
             The matplotlib axis of the bar chart.
        """
        period = kwargs.pop("period", "day")
        unit = kwargs.pop("unit", "teu")
        ax = kwargs.pop("ax", None)
        figsize = kwargs.pop("figsize", None)
        assert len(kwargs) == 0, (
            f"The following keys have not been processed: {list(kwargs.keys())}"
        )

        validate_throughput_unit(unit)

        comparison = self._get_updated_preview().get_throughput_breakdown(period=period)
        return plot_terminal_throughput(comparison, period, unit, self.plot_title, ax=ax, figsize=figsize)
