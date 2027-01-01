from __future__ import annotations

from conflowgen.analyses.yard_throughput_analysis import YardThroughputAnalysis
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    _add_time_buffers,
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
        start_date = _as_datetime_bound(start_date, preview.start_date)
        end_date = _as_datetime_bound(end_date, preview.end_date, end=True)
        preview_data = preview.get_throughput_over_time(
            direction=direction, period=period, unit="containers", start_time=start_date, end_time=end_date,
        )
        directions = ("inbound", "outbound") if direction == "both" else (direction,)

        def _analysis_data(start, end):
            result = {}
            for selected_direction in directions:
                values = YardThroughputAnalysis.get_throughput_over_time(
                    direction=selected_direction,
                    period=period,
                    start_date=start,
                    end_date=end,
                    flow_direction=flow_direction,
                )
                for timestamp, value in values.items():
                    result[timestamp] = result.get(timestamp, 0) + value
            return result

        analysis_data = _analysis_data(start_date, end_date)
        preview_data, analysis_data = _add_time_buffers(
            preview_data, analysis_data, period,
            lambda start, end: preview._get_throughput_over_time(
                direction=direction, period=period, unit="containers",
                start_date=min(preview.start_date, start.date()), end_date=max(preview.end_date, end.date()),
                include_prior_arrivals=True, start_time=start, end_time=end,
            ),
            _analysis_data,
            analysis_start=start_date, analysis_end=end_date,
            extend_series_tails=True,
            pad_preview_start=True,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
