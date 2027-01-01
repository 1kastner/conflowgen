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
        preview_data = preview.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        analysis_data = analysis.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement, smoothen_peaks=smoothen_peaks,
        ).teu
        super().__init__(preview_data, analysis_data, check_input_freshness=True)
