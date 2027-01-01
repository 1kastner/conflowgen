from __future__ import annotations

from conflowgen.analyses.yard_throughput_analysis import YardThroughputAnalysis
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    _as_datetime_bound,
)


class YardThroughputComparison(AbstractTimeSeriesComparison):
    """Compare yard throughput in boxes for a common day/week/month period."""

    def __init__(
        self, preview: YardThroughputPreview, direction="both", period="day",
        start_date=None, end_date=None, flow_direction="all",
    ):
        """
        Args:
            preview: The yard throughput preview to compare against the generated data.
            direction: "both" (default), "inbound", or "outbound".
            period: "day" (default), "week", or "month".
            start_date: Start of the analysis time range; defaults to the preview's start date.
            end_date: End of the analysis time range; defaults to the preview's end date (inclusive).
            flow_direction: Filter the analysis by flow direction, or use "all". The preview is not filtered.
        """
        if period not in ("day", "week", "month"):
            raise ValueError("Yard-throughput period must be 'day', 'week', or 'month'.")
        preview_data = preview.get_throughput_over_time(direction=direction, period=period)
        start_date = _as_datetime_bound(start_date, preview.start_date)
        end_date = _as_datetime_bound(end_date, preview.end_date, end=True)
        parameters = {
            "period": period,
            "start_date": start_date,
            "end_date": end_date,
            "flow_direction": flow_direction,
        }
        if direction == "both":
            # The analysis counts one direction at a time and fills the requested time horizon.
            inbound = YardThroughputAnalysis.get_throughput_over_time(direction="inbound", **parameters)
            outbound = YardThroughputAnalysis.get_throughput_over_time(direction="outbound", **parameters)
            analysis_data = {
                window: inbound.get(window, 0) + outbound.get(window, 0)
                for window in inbound.keys() | outbound.keys()
            }
        else:
            analysis_data = YardThroughputAnalysis.get_throughput_over_time(direction=direction, **parameters)
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
