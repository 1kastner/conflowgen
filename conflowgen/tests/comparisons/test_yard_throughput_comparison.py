import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from conflowgen.comparisons.yard_throughput_comparison import YardThroughputComparison


class TestYardThroughputComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_yard_throughput_forwards_period_and_flow_direction(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda direction, period: {self.day: 5.0},
        )
        with patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 8.0},
        ) as analysis:
            result = YardThroughputComparison(
                preview, direction="outbound", period="month", flow_direction="export"
            ).get_comparison()
        analysis.assert_called_once_with(
            direction="outbound",
            period="month",
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            flow_direction="export",
        )
        self.assertEqual(result.difference.loc[self.day], 3.0)
