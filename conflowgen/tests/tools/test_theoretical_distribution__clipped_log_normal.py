import unittest
from unittest import mock

from conflowgen.tools.continuous_distribution import ClippedLogNormal


class TestClippedLogNormal(unittest.TestCase):
    def setUp(self) -> None:
        self.cln = ClippedLogNormal(average=5, variance=2, minimum=1, maximum=15)

    def assertArrayEqual(self, array_1, array_2, msg=""):  # pylint: disable=invalid-name
        self.assertListEqual(list(array_1), list(array_2), msg=msg)

    def test_minimum_is_respected(self):
        self.assertArrayEqual(self.cln.get_probabilities([0.5, 4]), [0, 1])
        self.assertArrayEqual(self.cln.get_probabilities([0, 6]), [0, 1])
        self.assertArrayEqual(self.cln.get_probabilities([-2, 5]), [0, 1])

    def test_maximum_is_respected(self):
        self.assertArrayEqual(self.cln.get_probabilities([14, 15.1]), [1, 0])
        self.assertArrayEqual(self.cln.get_probabilities([14, 16]), [1, 0])
        self.assertArrayEqual(self.cln.get_probabilities([14, 100]), [1, 0])

    def test_lognorm_properties(self):
        self.assertAlmostEqual(self.cln._lognorm.mean(), 5)  # pylint: disable=protected-access
        self.assertAlmostEqual(self.cln._lognorm.var(), 2)  # pylint: disable=protected-access

    def test_reversed_distribution(self):
        probs_normal = self.cln.get_probabilities([2, 5, 10])
        probs_reversed = self.cln.get_probabilities([2, 5, 10], reversed_distribution=True)
        self.assertArrayEqual(list(probs_normal), list(probs_reversed[::-1]))

    def test_to_dict(self):
        result = self.cln.to_dict()
        self.assertEqual(result["distribution_name"], "lognormal")
        self.assertEqual(result["average_number_of_hours"], 5)
        self.assertEqual(result["variance"], 2)
        self.assertEqual(result["maximum_number_of_hours"], 15)
        self.assertEqual(result["minimum_number_of_hours"], 1)

    def test_from_database_entry(self):
        entry = mock.MagicMock()
        entry.average_number_of_hours = 5
        entry.variance = 2
        entry.minimum_number_of_hours = 1
        entry.maximum_number_of_hours = 15
        result = ClippedLogNormal.from_database_entry(entry)
        self.assertIsInstance(result, ClippedLogNormal)
        self.assertEqual(result.average, 5)
        self.assertEqual(result.variance, 2)
        self.assertEqual(result.minimum, 1)
        self.assertEqual(result.maximum, 15)
        self.assertEqual(result.unit, "h")
