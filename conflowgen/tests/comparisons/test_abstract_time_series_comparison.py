import datetime
import unittest

import numpy as np
from conflowgen.comparisons import AbstractTimeSeriesComparison
from conflowgen.comparisons.abstract_time_series_comparison import _add_time_buffers


class TestAbstractTimeSeriesComparison(unittest.TestCase):
    def test_buffers_use_calculated_values_and_correct_calendar_periods(self):
        first = datetime.datetime(2025, 1, 1)
        last = datetime.datetime(2025, 2, 1)
        previous = datetime.datetime(2024, 12, 1)
        following = datetime.datetime(2025, 3, 1)
        preview, analysis = _add_time_buffers(
            {first: 7}, {first: 4, last: 0}, "month",
            lambda start, end: {previous: 3, following: 6},
            lambda start, end: {previous: 9, last: 8, following: 5},
            analysis_start=first, analysis_end=first,
        )
        self.assertEqual(preview, {previous: 3, first: 7, following: 6})
        self.assertEqual(analysis, {previous: 9, first: 4, last: 8, following: 5})

    def test_empty_series_do_not_request_buffers(self):
        def unexpected(*_args):
            self.fail("Empty series should not be recalculated")

        self.assertEqual(({}, {}), _add_time_buffers({}, {}, "day", unexpected, unexpected))

    def test_extending_occupancy_tails_preserves_missing_interior_values(self):
        first = datetime.datetime(2025, 1, 1)
        middle = first + datetime.timedelta(hours=1)
        last = first + datetime.timedelta(hours=2)
        preview, _ = _add_time_buffers(
            {first: 1, last: 2}, {first: 1, middle: 2, last: 3}, "hour",
            lambda start, end: {first: 1, middle: 9, last: 2},
            lambda start, end: {},
            extend_series_tails=True,
        )
        self.assertNotIn(middle, preview)

    def test_aligns_sorted_union_without_changing_values(self):
        first = datetime.datetime(2025, 1, 2)
        second = datetime.datetime(2025, 1, 1)
        comparison = AbstractTimeSeriesComparison(
            {first: 12, second: 5},
            {first: 9, datetime.datetime(2025, 1, 3): 20},
        ).get_comparison()
        self.assertEqual(list(comparison.index), [second, first, datetime.datetime(2025, 1, 3)])
        self.assertEqual(comparison.preview.loc[first], 12)
        self.assertEqual(comparison.analysis.loc[first], 9)
        self.assertEqual(comparison.difference.loc[first], -3)

    def test_missing_buckets_remain_nan_and_difference_is_nan(self):
        comparison = AbstractTimeSeriesComparison(
            {1: 2}, {2: 7}
        ).get_comparison()
        self.assertTrue(np.isnan(comparison.preview.loc[2]))
        self.assertTrue(np.isnan(comparison.analysis.loc[1]))
        self.assertTrue(np.isnan(comparison.difference.loc[1]))
        self.assertTrue(np.isnan(comparison.difference.loc[2]))

    def test_empty_series(self):
        comparison = AbstractTimeSeriesComparison({}, {}).get_comparison()
        self.assertTrue(comparison.preview.empty)
        self.assertTrue(comparison.analysis.empty)
        self.assertTrue(comparison.difference.empty)

    def test_rejects_non_mapping_data(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison([1, 2], {}).get_comparison()

    def test_rejects_non_numeric_values(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison({1: "not a number"}, {}).get_comparison()

    def test_rejects_mixed_incompatible_time_key_types(self):
        with self.assertRaises(TypeError):
            AbstractTimeSeriesComparison(
                {datetime.datetime(2025, 1, 1): 1}, {1: 2}
            ).get_comparison()

    def test_rejects_duplicate_keys_from_custom_mapping(self):
        class DuplicateMapping(dict):
            def items(self):
                return [(1, 2), (1, 3)]

        with self.assertRaises(ValueError):
            AbstractTimeSeriesComparison(DuplicateMapping(), {}).get_comparison()
