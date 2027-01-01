from __future__ import annotations

import datetime

from conflowgen.analyses.quay_side_throughput_analysis import QuaySideThroughputAnalysis
from conflowgen.analyses.rail_gate_throughput_analysis import RailGateThroughputAnalysis
from conflowgen.analyses.truck_gate_throughput_analysis import TruckGateThroughputAnalysis
from conflowgen.analyses.yard_capacity_analysis import YardCapacityAnalysis
from conflowgen.analyses.yard_throughput_analysis import YardThroughputAnalysis
from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview
from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison


def _as_datetime_bound(value, fallback, *, end=False):
    """Use a preview's inclusive date horizon when no explicit analysis bound is given."""
    if value is not None:
        return value
    if isinstance(fallback, datetime.datetime):
        return fallback
    return datetime.datetime.combine(
        fallback, datetime.time.max if end else datetime.time.min
    )


class QuaySideThroughputComparison(AbstractTimeSeriesComparison):
    """Compare estimated and generated quay-side throughput."""

    def __init__(
        self, preview: QuaySideThroughputPreview, start_date=None, end_date=None,
        direction="both", period="day",
    ):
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
        super().__init__(preview_data, analysis_data)


class TruckGateThroughputComparison(AbstractTimeSeriesComparison):
    """Compare hourly truck-gate throughput using a 168-hour typical-week profile."""

    def __init__(
        self, preview: TruckGateThroughputPreview, start_date=None, end_date=None,
        inbound=True, outbound=True,
    ):
        # The preview is a typical-week profile. Aggregate calendar analysis into
        # the same Monday-based hour-of-week buckets to avoid mixing key types.
        preview_data = preview.get_weekly_truck_arrivals(inbound=inbound, outbound=outbound)
        if start_date is None:
            start_date = datetime.datetime.combine(preview.start_date, datetime.time.min)
        if end_date is None:
            end_date = datetime.datetime.combine(preview.end_date, datetime.time.max)
        calendar_data = TruckGateThroughputAnalysis.get_throughput_over_time(
            inbound=inbound, outbound=outbound, start_date=start_date, end_date=end_date,
        )
        grouped: dict[int, list[float]] = {}
        for timestamp, value in calendar_data.items():
            hour_of_week = timestamp.weekday() * 24 + timestamp.hour
            grouped.setdefault(hour_of_week, []).append(value)
        analysis_data = {
            hour: sum(values) / len(values) for hour, values in grouped.items()
        }
        super().__init__(preview_data, analysis_data)


class RailGateThroughputComparison(AbstractTimeSeriesComparison):
    """Compare daily rail-gate throughput in TEU."""

    def __init__(
        self, preview: RailGateThroughputPreview, start_date=None, end_date=None,
        inbound=True, outbound=True,
    ):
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
        super().__init__(preview_data, analysis_data)


class YardCapacityComparison(AbstractTimeSeriesComparison):
    """Compare hourly yard occupancy in TEU."""

    def __init__(
        self, preview: YardCapacityPreview, analysis: YardCapacityAnalysis,
        storage_requirement="all", smoothen_peaks=True,
    ):
        preview_data = preview.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        analysis_data = analysis.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        super().__init__(preview_data, analysis_data)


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
        super().__init__(preview_data, analysis_data)
