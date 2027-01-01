from __future__ import annotations

from conflowgen.analyses.yard_capacity_analysis import YardCapacityAnalysis
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    _add_time_buffers,
)


class YardCapacityComparison(AbstractTimeSeriesComparison):
    """Compare hourly yard occupancy in TEU."""

    def __init__(
        self, preview: YardCapacityPreview, analysis: YardCapacityAnalysis,
        storage_requirement="all", smoothen_peaks=True,
    ):
        """
        Args:
            preview: The yard capacity preview to compare against the generated data.
            analysis: The corresponding yard capacity analysis.
            storage_requirement: Restrict both series by storage requirement, or use "all".
            smoothen_peaks: Whether to smoothen the peaks in both series.
        """
        preview_data = preview.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        analysis_data = analysis.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        preview_data, analysis_data = _add_time_buffers(
            preview_data, analysis_data, "hour",
            lambda start, end: preview._get_used_yard_capacity_over_time(
                storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
                start_date=min(preview.start_date, start.date()), end_date=max(preview.end_date, end.date()),
                include_prior_arrivals=True,
            ).teu,
            lambda _start, _end: analysis_data,
            extend_series_tails=True,
        )
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
