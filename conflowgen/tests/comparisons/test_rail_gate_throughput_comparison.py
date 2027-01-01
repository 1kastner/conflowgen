import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from conflowgen.comparisons.rail_gate_throughput_comparison import (
    RailGateThroughputComparison,
)


class TestRailGateThroughputComparison(unittest.TestCase):
    def setUp(self):
        self.day = datetime.datetime(2025, 1, 6)

    def test_rail_gate_selects_inbound_only_and_converts_dates(self):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_daily_teu_over_time=lambda: {
                self.day.date(): SimpleNamespace(inbound=18.0, outbound=7.0)
            }
        )
        with patch(
            "conflowgen.comparisons.rail_gate_throughput_comparison.RailGateThroughputAnalysis.get_throughput_over_time",
            return_value={self.day: 16.0},
        ) as analysis:
            result = RailGateThroughputComparison(
                preview, inbound=True, outbound=False
            ).get_comparison()
        analysis.assert_called_once_with(
            inbound=True,
            outbound=False,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
        )
        self.assertEqual(result.preview.loc[self.day], 18.0)
        self.assertEqual(result.analysis.loc[self.day], 16.0)
        self.assertEqual(result.difference.loc[self.day], -2.0)

    def test_rail_gate_rejects_both_directions_disabled(self):
        with self.assertRaises(ValueError):
            RailGateThroughputComparison(None, inbound=False, outbound=False)
