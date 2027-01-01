import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import matplotlib.pyplot as plt
from conflowgen.comparisons.abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
)
from conflowgen.comparisons.rail_gate_throughput_comparison import (
    RailGateThroughputComparison,
)
from conflowgen.comparisons.rail_gate_throughput_comparison_report import (
    RailGateThroughputComparisonReport,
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
        analysis.assert_any_call(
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

    def test_report_shows_no_data_when_both_series_are_empty(self):
        report = RailGateThroughputComparisonReport(AbstractTimeSeriesComparison({}, {}))
        self.assertIn("No data", report.get_report_as_text())
        figure = report.get_report_as_graph()
        try:
            self.assertTrue(any(text.get_text() == "No data" for text in figure.axes[0].texts))
        finally:
            plt.close(figure)

    def test_report_preserves_one_sided_and_zero_data(self):
        for preview, analysis in (({self.day: 5}, {}), ({self.day: 0}, {self.day: 0})):
            with self.subTest(preview=preview, analysis=analysis):
                report = RailGateThroughputComparisonReport(AbstractTimeSeriesComparison(preview, analysis))
                figure = report.get_report_as_graph()
                try:
                    self.assertEqual(len(figure.axes), 2)
                    self.assertFalse(any(text.get_text() == "No data" for text in figure.axes[0].texts))
                    self.assertEqual(figure.axes[0].lines[0].get_ydata()[0], next(iter(preview.values())))
                    if not analysis:
                        self.assertIn("no overlapping timestamps", report.get_report_as_text())
                finally:
                    plt.close(figure)

    def test_buffers_recalculate_preview_and_analysis_outside_selected_dates(self):
        day = self.day

        class ScheduledPreview:
            start_date = day.date()
            end_date = day.date()

            def get_daily_teu_over_time(self):
                return {
                    self.start_date + datetime.timedelta(days=offset): SimpleNamespace(inbound=2, outbound=0)
                    for offset in range((self.end_date - self.start_date).days + 1)
                }

        preview = ScheduledPreview()
        previous = day - datetime.timedelta(days=1)
        following = day + datetime.timedelta(days=1)
        with patch(
            "conflowgen.comparisons.rail_gate_throughput_comparison.RailGateThroughputAnalysis.get_throughput_over_time",
            side_effect=[{previous: 0, day: 4, following: 0}, {
                previous - datetime.timedelta(days=1): 3,
                previous: 5, day: 4, following: 6,
                following + datetime.timedelta(days=1): 7,
            }],
        ):
            result = RailGateThroughputComparison(preview, inbound=True, outbound=False).get_comparison()

        self.assertEqual(preview.start_date, day.date())
        self.assertEqual(preview.end_date, day.date())
        self.assertEqual(list(result.analysis), [3, 5, 4, 6, 7])
        self.assertEqual(result.preview.iloc[0], 2)
        self.assertEqual(result.preview.iloc[-1], 2)
