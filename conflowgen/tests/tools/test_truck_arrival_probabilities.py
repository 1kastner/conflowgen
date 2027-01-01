import datetime
import unittest

from conflowgen.tools.continuous_distribution import Uniform
from conflowgen.tools.truck_arrival_probabilities import (
    SumOfProbabilitiesDoesNotEqualOneException,
    get_expected_truck_arrival_slots,
    get_truck_arrival_probabilities,
)


class TestTruckArrivalProbabilities(unittest.TestCase):
    def test_delivery_respects_weekly_closures_and_cutoff(self):
        weekly = {hour: 1.0 for hour in range(168)}
        weekly[9] = 0.0
        anchor = datetime.datetime(2025, 1, 6, 12)

        slots, duration = get_expected_truck_arrival_slots(anchor, Uniform(1, 5), weekly, delivery=True)

        self.assertEqual(duration, datetime.timedelta(minutes=59))
        self.assertEqual(slots, {
            datetime.datetime(2025, 1, 6, 8): 0.5,
            datetime.datetime(2025, 1, 6, 10): 0.5,
        })

    def test_pickup_matches_generator_slot_offset(self):
        weekly = {hour: 1.0 for hour in range(168)}
        weekly[14] = 0.0
        anchor = datetime.datetime(2025, 1, 6, 12)

        slots, duration = get_expected_truck_arrival_slots(anchor, Uniform(1, 5), weekly, delivery=False)

        self.assertEqual(duration, datetime.timedelta(minutes=59))
        self.assertEqual(set(slots), {
            datetime.datetime(2025, 1, 6, 14),
            datetime.datetime(2025, 1, 6, 15),
            datetime.datetime(2025, 1, 6, 16),
        })
        self.assertAlmostEqual(sum(slots.values()), 1)

    def test_fractional_delivery_cutoff_uses_generator_rounding(self):
        first = datetime.datetime(2025, 1, 6, 9)
        step = 1.2673241102069301
        last_hour = 9 + 98.6946037993067
        weekly = {9.0: 1.0, 9.0 + step: 1.0, last_hour: 1.0}
        anchor = datetime.datetime(2025, 1, 10, 12, 56, 42, 940474)

        slots, _duration = get_expected_truck_arrival_slots(anchor, Uniform(0, 100), weekly, delivery=True)

        self.assertIn(first + datetime.timedelta(hours=last_hour - 9), slots)
        self.assertAlmostEqual(sum(slots.values()), 1)

    def test_no_matching_probability_raises_generator_exception(self):
        with self.assertRaises(SumOfProbabilitiesDoesNotEqualOneException):
            get_truck_arrival_probabilities(Uniform(2, 3), {0: 0.0, 1: 1.0}, reversed_distribution=False)
