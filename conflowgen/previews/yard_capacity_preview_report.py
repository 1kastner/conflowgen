from __future__ import annotations

import datetime
import statistics
import typing

import matplotlib.axes
import matplotlib.pyplot as plt
import pandas as pd

from conflowgen.previews.yard_capacity_preview import YardCapacityPreview
from conflowgen.reporting import AbstractReportWithMatplotlib
from conflowgen.reporting.no_data_plot import no_data_text


class YardCapacityPreviewReport(AbstractReportWithMatplotlib):
    """
    Report the yard capacity preview as text or a graph with hourly and average estimates.
    """

    report_description = """
    Preview the used capacity in the yard based on scheduled arrivals and the average container dwell time.
    This estimate does not use generated container instances and can differ from the post-generation analysis.
    The graph also shows a separate average estimate for all storage requirements, based on the total scheduled
    inbound volume and the scenario duration; it is not an estimate of peak capacity.
    """

    def __init__(self):
        super().__init__()
        self.preview = YardCapacityPreview(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )
        self._series: pd.Series | None = None

    def get_report_as_text(self, **kwargs) -> str:
        storage_requirement, used_capacity = (
            self._get_used_yard_capacity_based_on_storage_requirement(kwargs)
        )
        if used_capacity:
            values = list(used_capacity.values())
            maximum = max(values)
            average = statistics.mean(values)
            stddev = statistics.stdev(values) if len(values) > 1 else 0
        else:
            maximum = average = 0
            stddev = -1

        report = "\n"
        report += (
            "storage requirement = "
            + self._get_storage_requirement_representation(storage_requirement)
            + "\n"
        )
        report += "                                      (reported in TEU)\n"
        report += f"maximum used yard capacity:                 {maximum:>10.1f}\n"
        report += f"average used yard capacity:                 {average:>10.1f}\n"
        report += f"standard deviation:                         {stddev:>10.1f}\n"
        report += "(rounding errors might exist)\n"
        return report

    def get_report_as_graph(self, **kwargs) -> matplotlib.axes.Axes:
        storage_requirement, yard_capacity = (
            self._get_used_yard_capacity_based_on_storage_requirement(kwargs)
        )
        average_capacity = self.preview.get_average_used_yard_capacity()
        fig, (ax, average_ax) = plt.subplots(
            2, 1, figsize=(9, 5), gridspec_kw={"height_ratios": [4, 1]}
        )
        if not yard_capacity:
            no_data_text(ax)
        else:
            self._series = pd.Series(yard_capacity)
            self._series.plot(ax=ax)
        x_label = f"storage requirement = {self._get_storage_requirement_representation(storage_requirement)}"
        ax.set_xlabel(x_label)
        ax.set_ylabel("Used yard capacity (in TEU)")
        ax.set_title("Yard capacity preview")
        bars = average_ax.barh(["All storage requirements"], [average_capacity])
        average_ax.bar_label(bars, fmt="%.1f", padding=3)
        average_ax.set_xlabel("Estimated average yard capacity (TEU)")
        average_ax.margins(x=0.15)
        fig.tight_layout()
        return ax

    def _get_used_yard_capacity_based_on_storage_requirement(
        self, kwargs
    ) -> tuple[typing.Any, dict[datetime.datetime, float]]:
        storage_requirement = kwargs.pop("storage_requirement", None)
        assert self.start_date is not None
        assert self.end_date is not None
        assert self.transportation_buffer is not None
        self.preview.update(
            start_date=self.start_date,
            end_date=self.end_date,
            transportation_buffer=self.transportation_buffer,
        )
        result = self.preview.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement
        )
        return storage_requirement, result.teu
