from __future__ import annotations

import datetime

from conflowgen.analyses.truck_gate_throughput_analysis import (
    TruckGateThroughputAnalysis,
)
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison


class TruckGateThroughputComparison(AbstractTimeSeriesComparison):
    """Compare hourly truck-gate throughput over the complete scenario horizon."""

    def __init__(
        self, preview: TruckGateThroughputPreview, start_date=None, end_date=None,
        inbound=True, outbound=True,
    ):
        """
        Args:
            preview: The truck gate throughput preview to compare against the generated data.
            start_date: Start of the analysis time range; defaults to the preview's start date.
            end_date: End of the analysis time range; defaults to the preview's end date (inclusive).
            inbound: Include inbound truck arrivals.
            outbound: Include outbound truck arrivals.
        """
        preview_data = preview.get_truck_arrivals_over_time(
            inbound=inbound, outbound=outbound,
        )
        if start_date is None:
            start_date = datetime.datetime.combine(preview.start_date, datetime.time.min)
        if end_date is None:
            end_date = datetime.datetime.combine(preview.end_date, datetime.time.max)
        analysis_data = TruckGateThroughputAnalysis.get_throughput_over_time(
            inbound=inbound, outbound=outbound, start_date=start_date, end_date=end_date,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
