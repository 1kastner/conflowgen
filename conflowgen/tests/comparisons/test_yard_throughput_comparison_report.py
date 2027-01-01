import unittest

import matplotlib.pyplot as plt
from conflowgen.comparisons.abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
)
from conflowgen.comparisons.yard_throughput_comparison_report import (
    YardThroughputComparisonReport,
)


class TestYardThroughputComparisonReport(unittest.TestCase):
    def test_report_creates_two_axes_and_text(self):
        report = YardThroughputComparisonReport(
            AbstractTimeSeriesComparison({1: 4, 2: 6}, {1: 5, 2: 3})
        )
        self.assertIn("2 comparable", report.get_report_as_text())
        figure = report.get_report_as_graph()
        self.assertEqual(len(figure.axes), 2)
        self.assertEqual(list(figure.axes[1].lines[0].get_ydata()), [1.0, -3.0])
        plt.close(figure)
