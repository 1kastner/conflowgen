from __future__ import annotations

from conflowgen.analyses.yard_throughput_analysis import YardThroughputAnalysis
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison, _as_datetime_bound


class YardThroughputComparison(AbstractTimeSeriesComparison):
    """Compare yard throughput in boxes for a common day/week/month period."""

    def __init__(
        self, preview: YardThroughputPreview, direction="both", period="day",
        start_date=None, end_date=None, flow_direction="all",
    ):
        if period not in ("day", "week", "month"):
            raise ValueError("Yard-throughput period must be 'day', 'week', or 'month'.")
        preview_data = preview.get_throughput_over_time(direction=direction, period=period)
        start_date = _as_datetime_bound(start_date, preview.start_date)
        end_date = _as_datetime_bound(end_date, preview.end_date, end=True)
        analysis_data = YardThroughputAnalysis.get_throughput_over_time(
            direction=direction,
            period=period,
            start_date=start_date,
            end_date=end_date,
            flow_direction=flow_direction,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
