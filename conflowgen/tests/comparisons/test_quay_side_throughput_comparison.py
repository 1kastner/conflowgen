import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from conflowgen.comparisons.quay_side_throughput_comparison import (
    QuaySideThroughputComparison,
)


class TestQuaySideThroughputComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_quay_side_forwards_period_and_direction_consistently(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda period, direction: {self.day: 10.0},
        )
        with patch(
            "conflowgen.comparisons.quay_side_throughput_comparison.QuaySideThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 12.0},
        ) as analysis:
            result = QuaySideThroughputComparison(
                preview, direction="inbound", period="week"
            ).get_comparison()
        self.assertEqual(result.preview.loc[self.day], 10.0)
        self.assertEqual(result.analysis.loc[self.day], 12.0)
        self.assertEqual(result.difference.loc[self.day], 2.0)
        analysis.assert_called_once_with(
            inbound=True, outbound=False,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            period="week"
        )

    def test_quay_comparison_rejects_hour_period(self):
        with self.assertRaises(ValueError):
            QuaySideThroughputComparison(None, period="hour")
