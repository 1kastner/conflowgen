from __future__ import annotations

from conflowgen.analyses.quay_side_throughput_analysis import QuaySideThroughputAnalysis
from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    _as_datetime_bound,
)


class QuaySideThroughputComparison(AbstractTimeSeriesComparison):
    """Compare estimated and generated quay-side throughput."""

    def __init__(
        self, preview: QuaySideThroughputPreview, start_date=None, end_date=None,
        direction="both", period="day",
    ):
        """
        Args:
            preview: The quay-side throughput preview to compare against the generated data.
            start_date: Start of the analysis time range; defaults to the preview's start date.
            end_date: End of the analysis time range; defaults to the preview's end date (inclusive).
            direction: "both" (default), "inbound", or "outbound".
            period: "day" (default), "week", or "month".
        """
        if period not in ("day", "week", "month"):
            raise ValueError("Quay-side period must be 'day', 'week', or 'month'.")
        preview_data = preview.get_throughput_over_time(period=period, direction=direction)
        start_date = _as_datetime_bound(start_date, preview.start_date)
        end_date = _as_datetime_bound(end_date, preview.end_date, end=True)
        analysis_data = QuaySideThroughputAnalysis.get_throughput_over_time(
            inbound=direction in ("both", "inbound"),
            outbound=direction in ("both", "outbound"),
            start_date=start_date,
            end_date=end_date,
            period=period,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
