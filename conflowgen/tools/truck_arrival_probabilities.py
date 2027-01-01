from __future__ import annotations

import datetime
import math
from copy import copy

from conflowgen.tools.continuous_distribution import (
    ContinuousDistribution,
    multiply_discretized_probability_densities,
)
from conflowgen.tools.weekly_distribution import WeeklyDistribution


class SumOfProbabilitiesDoesNotEqualOneException(Exception):
    pass


def get_truck_arrival_probabilities(
    dwell_time: ContinuousDistribution, arrival_slice: dict[float, float], *, reversed_distribution: bool
) -> dict[float, float]:
    """Combine the truck arrival and dwell-time probabilities for each available slot."""
    windows = list(arrival_slice)
    truck_probabilities = list(arrival_slice.values())
    dwell_probabilities = dwell_time.get_probabilities(windows, reversed_distribution=reversed_distribution)
    probabilities = multiply_discretized_probability_densities(truck_probabilities, dwell_probabilities)
    if sum(probabilities) == 0:
        raise SumOfProbabilitiesDoesNotEqualOneException(
            f"No truck slots available! {truck_probabilities} and {probabilities} just do not match."
        )
    return dict(zip(windows, probabilities))


def get_truck_arrival_slot_slice(
    anchor: datetime.datetime,
    dwell_time: ContinuousDistribution,
    weekly: WeeklyDistribution,
    slot_length_hours: float,
    *,
    delivery: bool,
) -> tuple[datetime.datetime, dict[float, float], float]:
    """Return the first slot, weekly slice, and duration. Dwell bounds must be rounded to whole hours."""
    duration_hours = slot_length_hours - 1 / 60
    # Weekly weights use whole-hour anchors; partial hours are not rescaled.
    anchor_hour = anchor.replace(minute=0, second=0, microsecond=0)
    if delivery:
        first = anchor_hour - datetime.timedelta(hours=dwell_time.maximum - 1)
        arrival_slice = weekly.get_distribution_slice(start_as_datetime=first)
        latest = anchor - datetime.timedelta(hours=dwell_time.minimum)
        for offset in arrival_slice:
            if first + datetime.timedelta(hours=offset + duration_hours) > latest:
                arrival_slice[offset] = 0
    else:
        # Pickup offsets start at the anchor hour, but use the next hour's weekly weights.
        first = anchor_hour
        arrival_slice = weekly.get_distribution_slice(anchor_hour + datetime.timedelta(hours=1))
    return first, arrival_slice, duration_hours


def get_expected_truck_arrival_slots(
    anchor: datetime.datetime,
    dwell_time: ContinuousDistribution,
    weekly_fractions: dict[float, float],
    *,
    delivery: bool,
) -> tuple[dict[datetime.datetime, float], datetime.timedelta]:
    """Return generated truck-slot probabilities and their uniform within-slot duration."""
    dwell = copy(dwell_time)
    dwell.minimum = math.ceil(dwell.minimum)
    dwell.maximum = math.floor(dwell.maximum)
    pairs = sorted(weekly_fractions.items())
    if len(pairs) < 2:
        raise ValueError("At least two truck arrival slots are required.")
    slot_hours = pairs[1][0] - pairs[0][0]
    duration = datetime.timedelta(hours=slot_hours - 1 / 60)
    if duration <= datetime.timedelta(0):
        raise ValueError("Truck arrival slot duration must exceed one minute.")
    maximum = math.floor(dwell.maximum) - int(delivery)
    weekly = WeeklyDistribution(hour_fraction_pairs=pairs, size_of_time_window_in_hours=maximum)
    first, arrival_slice, _ = get_truck_arrival_slot_slice(
        anchor, dwell, weekly, slot_hours, delivery=delivery,
    )
    probabilities = get_truck_arrival_probabilities(dwell, arrival_slice, reversed_distribution=delivery)
    return {
        first + datetime.timedelta(hours=offset): probability
        for offset, probability in probabilities.items() if probability > 0
    }, duration
