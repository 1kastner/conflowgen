from __future__ import annotations

from conflowgen.analyses.yard_capacity_analysis import YardCapacityAnalysis
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview

from .abstract_time_series_comparison import AbstractTimeSeriesComparison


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
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
