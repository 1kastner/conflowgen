from __future__ import annotations

import datetime

from conflowgen.analyses.rail_gate_throughput_analysis import RailGateThroughputAnalysis
from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    _as_datetime_bound,
)


class RailGateThroughputComparison(AbstractTimeSeriesComparison):
    """Compare daily rail-gate throughput in TEU."""

    def __init__(
        self, preview: RailGateThroughputPreview, start_date=None, end_date=None,
        inbound=True, outbound=True,
    ):
        """
        Args:
            preview: The rail gate throughput preview to compare against the generated data.
            start_date: Start of the analysis time range; defaults to the preview's start date.
            end_date: End of the analysis time range; defaults to the preview's end date (inclusive).
            inbound: Include inbound container moves.
            outbound: Include outbound container moves.
        """
        if not inbound and not outbound:
            raise ValueError("At least one of inbound or outbound must be True.")
        preview_data = {
            datetime.datetime.combine(day, datetime.time.min): (
                values.inbound if inbound and not outbound else
                values.outbound if outbound and not inbound else
                values.inbound + values.outbound
            )
            for day, values in preview.get_daily_teu_over_time().items()
        }
        start_date = _as_datetime_bound(start_date, preview.start_date)
        end_date = _as_datetime_bound(end_date, preview.end_date, end=True)
        analysis_data = RailGateThroughputAnalysis.get_throughput_over_time(
            inbound=inbound, outbound=outbound, start_date=start_date, end_date=end_date,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
