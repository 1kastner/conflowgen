import datetime
import unittest
from types import SimpleNamespace

from conflowgen.comparisons.yard_capacity_comparison import YardCapacityComparison


class TestYardCapacityComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_yard_capacity_compares_teu_series_with_same_filters(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_used_yard_capacity_over_time=lambda storage_requirement, smoothen_peaks:
                SimpleNamespace(teu={self.day: 30.0}),
            _get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(teu={self.day: 30.0}),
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

    def test_comparison_extends_continuous_occupancy_to_both_series(self):
        hours = [self.day + datetime.timedelta(hours=hour) for hour in range(7)]
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(
                teu={hours[3]: 30.0, hours[4]: 20.0, hours[5]: 0.0}
            ),
            _get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(
                teu={hours[1]: 5.0, hours[2]: 10.0, hours[3]: 30.0, hours[4]: 20.0, hours[5]: 0.0}
            ),
        )
        analysis = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(
                teu={hours[0]: 0.0, hours[1]: 2.0, hours[2]: 3.0, hours[3]: 4.0}
            )
        )

        result = YardCapacityComparison(preview, analysis).get_comparison()

        self.assertEqual(result.preview.loc[hours[0]], 0.0)
        self.assertEqual(result.preview.loc[hours[1]], 5.0)
        self.assertEqual(result.preview.loc[hours[2]], 10.0)
        self.assertEqual(result.analysis.loc[hours[4]], 0.0)
        self.assertEqual(result.analysis.loc[hours[5]], 0.0)
        self.assertFalse(result.preview.isna().any())
        self.assertFalse(result.analysis.isna().any())
