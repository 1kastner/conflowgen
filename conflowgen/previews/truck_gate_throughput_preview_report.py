from abc import ABC

import matplotlib
import matplotlib.axes
import matplotlib.dates
import pandas as pd
from matplotlib import pyplot as plt

from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview
from conflowgen.reporting import AbstractReportWithMatplotlib


class TruckGateThroughputPreviewReport(AbstractReportWithMatplotlib, ABC):
    """Report the expected truck gate throughput over the complete scenario horizon."""

    report_description = """This report previews the expected hourly truck gate throughput over the
    complete scenario period, based on schedules and input distributions."""

    def __init__(self):
        super().__init__()
        self.preview = TruckGateThroughputPreview(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ],
    ):
        self.preview.hypothesize_with_mode_of_transport_distribution(
            mode_of_transport_distribution
        )

    def _get_updated_preview(self) -> TruckGateThroughputPreview:
        assert self.start_date is not None
        assert self.end_date is not None
        assert self.transportation_buffer is not None
        self.preview.update(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )
        return self.preview

    def get_report_as_text(
        self, inbound: bool = True, outbound: bool = True, **kwargs
    ) -> str:
        arrivals = self._get_updated_preview().get_truck_arrivals_over_time(inbound, outbound)
        if not arrivals:
            return "No expected truck arrivals in the scenario period."

        daily = pd.Series(arrivals, dtype=float).resample("D").sum()
        daily_df = daily.rename("Trucks").reset_index()
        daily_df.columns = ["date", "Trucks"]
        summary = pd.DataFrame({
            "Minimum (trucks/day)": [daily.min()],
            "Maximum (trucks/day)": [daily.max()],
            "Average (trucks/day)": [daily.mean()],
            "Total trucks": [daily.sum()],
        }).round(2)
        return (
            "Expected daily truck gate throughput:\n"
            + self._format_as_table(daily_df, headers="keys", showindex=False, floatfmt=".2f")
            + "\n\n"
            + self._format_as_table(summary, headers="keys", showindex=False, floatfmt=".2f")
        )

    def get_report_as_graph(
        self, inbound: bool = True, outbound: bool = True,
        figsize: tuple[float, float] | None = None, **kwargs
    ) -> matplotlib.axes.Axes:
        arrivals = self._get_updated_preview().get_truck_arrivals_over_time(inbound, outbound)
        if figsize is None:
            figsize = (15, 3)
        _fig, ax = plt.subplots(figsize=figsize)
        if arrivals:
            series = pd.Series(arrivals, dtype=float).sort_index()
            ax.plot(series.index, series.values)
        ax.set_title("Expected truck gate throughput over the scenario period")
        ax.set_xlabel("Time")
        ax.set_ylabel("Expected number of trucks per hour")
        ax.xaxis.set_major_locator(matplotlib.dates.AutoDateLocator())
        ax.xaxis.set_major_formatter(matplotlib.dates.ConciseDateFormatter(ax.xaxis.get_major_locator()))
        ax.grid(True)
        return ax
