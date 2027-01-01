import datetime
import unittest

import numpy as np

from conflowgen.comparisons import AbstractTimeSeriesComparison


class TestAbstractTimeSeriesComparison(unittest.TestCase):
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
