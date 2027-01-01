import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import matplotlib.pyplot as plt
from conflowgen.comparisons.quay_side_throughput_comparison import (
    QuaySideThroughputComparison,
)
from conflowgen.comparisons.quay_side_throughput_comparison_report import (
    QuaySideThroughputComparisonReport,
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
        analysis.assert_any_call(
            inbound=True, outbound=False,
            start_date=datetime.datetime(2025, 1, 6, 0, 0),
            end_date=datetime.datetime(2025, 1, 6, 23, 59, 59, 999999),
            period="week"
        )
        analysis.assert_any_call(
            inbound=True, outbound=False,
            start_date=datetime.datetime(2024, 12, 30, 0, 0),
            end_date=datetime.datetime(2025, 1, 19, 23, 59, 59, 999999),
            period="week",
        )

    def test_quay_comparison_rejects_hour_period(self):
        with self.assertRaises(ValueError):
            QuaySideThroughputComparison(None, period="hour")

    def test_single_vessel_preview_peak_is_connected_to_buffer(self):
        previous = self.day - datetime.timedelta(days=1)
        following = self.day + datetime.timedelta(days=1)
        preview = SimpleNamespace(
            start_date=previous.date(),
            end_date=following.date(),
            get_throughput_over_time=lambda period, direction: {
                previous: 0, self.day: 3732.0, following: 0,
            },
        )
        with patch(
            "conflowgen.comparisons.quay_side_throughput_comparison.QuaySideThroughputAnalysis.get_throughput_over_time",
            return_value={previous: 0, self.day: 3704, following: 0},
        ):
            comparison = QuaySideThroughputComparison(preview)

        figure = QuaySideThroughputComparisonReport(comparison).get_figure()
        try:
            preview_line, analysis_line = figure.axes[0].lines
            self.assertEqual(list(preview_line.get_ydata()), [0, 0, 3732, 0, 0])
            self.assertEqual(list(analysis_line.get_ydata()), [0, 0, 3704, 0, 0])
            self.assertEqual(preview_line.get_linestyle(), "-")
            self.assertEqual(analysis_line.get_linestyle(), "--")
            self.assertGreater(preview_line.get_linewidth(), analysis_line.get_linewidth())
        finally:
            plt.close(figure)
