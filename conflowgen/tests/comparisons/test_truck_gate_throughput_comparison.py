import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from conflowgen.comparisons.truck_gate_throughput_comparison import (
    TruckGateThroughputComparison,
)


class TestTruckGateThroughputComparison(unittest.TestCase):
    def test_truck_gate_compares_full_scenario_hourly_series(self):
        preview = SimpleNamespace(
            start_date=datetime.date(2025, 1, 6),
            end_date=datetime.date(2025, 1, 7),
            get_truck_arrivals_over_time=lambda inbound, outbound, **kwargs: {
                datetime.datetime(2025, 1, 6, 0): 2.5,
                datetime.datetime(2025, 1, 6, 1): 0.0,
            },
        )
        with patch(
            "conflowgen.comparisons.truck_gate_throughput_comparison.TruckGateThroughputAnalysis.get_throughput_over_time",
            return_value={
                datetime.datetime(2025, 1, 6, 0): 3,
                datetime.datetime(2025, 1, 6, 1): 1,
            },
        ) as analysis:
            result = TruckGateThroughputComparison(preview).get_comparison()
        analysis.assert_any_call(
            inbound=True,
            outbound=True,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 7, 23, 59, 59, 999999),
        )
        self.assertEqual(result.analysis.loc[datetime.datetime(2025, 1, 6, 0)], 3.0)
        self.assertEqual(result.difference.loc[datetime.datetime(2025, 1, 6, 0)], 0.5)
        self.assertEqual(result.analysis.loc[datetime.datetime(2025, 1, 6, 1)], 1.0)

    def test_truck_gate_compares_calendar_timestamps(self):
        preview = SimpleNamespace(
            start_date=datetime.date(2025, 1, 6),
            end_date=datetime.date(2025, 1, 19),
            get_truck_arrivals_over_time=lambda inbound, outbound, **kwargs: {
                datetime.datetime(2025, 1, 6, 0): 8,
                datetime.datetime(2025, 1, 6, 1): 4,
            },
        )
        monday = datetime.datetime(2025, 1, 6, 0)
        tuesday = datetime.datetime(2025, 1, 7, 0)
        with patch(
            "conflowgen.comparisons.truck_gate_throughput_comparison.TruckGateThroughputAnalysis.get_throughput_over_time",
            return_value={monday: 10, tuesday: 6},
        ):
            data = TruckGateThroughputComparison(preview).get_comparison()
        self.assertEqual(list(data.index), [
            monday - datetime.timedelta(hours=1), monday, monday + datetime.timedelta(hours=1),
            tuesday, tuesday + datetime.timedelta(hours=1),
        ])
        self.assertEqual(data.preview.loc[monday], 8)
        self.assertEqual(data.analysis.loc[monday], 10)
        self.assertEqual(data.difference.loc[monday], 2)
        self.assertTrue(np.isnan(data.preview.loc[tuesday]))
