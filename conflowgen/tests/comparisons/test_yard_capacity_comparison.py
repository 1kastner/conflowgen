import datetime
import unittest
from types import SimpleNamespace

from conflowgen.comparisons.yard_capacity_comparison import YardCapacityComparison


class TestYardCapacityComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_yard_capacity_compares_teu_series_with_same_filters(self):
        preview = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda storage_requirement, smoothen_peaks:
                SimpleNamespace(teu={self.day: 30.0})
        )
        analysis_object = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda storage_requirement, smoothen_peaks:
                SimpleNamespace(teu={self.day: 27.5})
        )
        result = YardCapacityComparison(
            preview, analysis_object, storage_requirement="empty", smoothen_peaks=False
        ).get_comparison()
        self.assertEqual(result.preview.loc[self.day], 30.0)
        self.assertEqual(result.analysis.loc[self.day], 27.5)
        self.assertEqual(result.difference.loc[self.day], -2.5)
