import unittest
from unittest import mock

from conflowgen.tools.continuous_distribution import Uniform


class TestUniform(unittest.TestCase):
    def setUp(self) -> None:
        self.cln = Uniform(minimum=1, maximum=15)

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

    def test_reversed_distribution(self):
        probs_normal = self.cln.get_probabilities([2, 5, 10])
        probs_reversed = self.cln.get_probabilities([2, 5, 10], reversed_distribution=True)
        self.assertArrayEqual(list(probs_normal), list(probs_reversed[::-1]))

    def test_cdf(self):
        self.assertArrayEqual(self.cln.get_cdf([0, 1, 8, 15, 16]), [0, 0, 0.5, 1, 1])

    def test_to_dict(self):
        result = self.cln.to_dict()
        self.assertEqual(result["distribution_name"], "uniform")
        self.assertIsNone(result["average_number_of_hours"])
        self.assertIsNone(result["variance"])
        self.assertEqual(result["maximum_number_of_hours"], 15)
        self.assertEqual(result["minimum_number_of_hours"], 1)

    def test_from_database_entry(self):
        entry = mock.MagicMock()
        entry.minimum_number_of_hours = 1
        entry.maximum_number_of_hours = 15
        result = Uniform.from_database_entry(entry)
        self.assertIsInstance(result, Uniform)
        self.assertEqual(result.minimum, 1)
        self.assertEqual(result.maximum, 15)
        self.assertEqual(result.unit, "h")
