import math

from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)


class TruckArrivalDistributionTableWithDuplicatesException(Exception):
    pass


class TruckArrivalFractionsUnequalOneException(Exception):
    pass


class InvalidHourInTheWeekValueException(Exception):
    pass


class TruckArrivalDistributionRepository:
    @staticmethod
    def _verify_truck_arrival_distribution(truck_arrivals: dict[int, float]):
        hour_in_the_week_values = truck_arrivals.keys()
        if min(hour_in_the_week_values) < 0:
            raise InvalidHourInTheWeekValueException(
                f"{min(hour_in_the_week_values)} is too small"
            )
        if max(hour_in_the_week_values) > (24 * 7):
            raise InvalidHourInTheWeekValueException(
                f"{max(hour_in_the_week_values)} is too large"
            )
        sum_of_all_fractions = sum(truck_arrivals.values())
        if not math.isclose(1, sum_of_all_fractions):
            raise TruckArrivalFractionsUnequalOneException(sum_of_all_fractions)

    @classmethod
    def get_distribution(cls) -> dict[int, float]:
        return {
            truck_arrival_entry.hour_in_the_week:  # pylint: disable=undefined-variable
            truck_arrival_entry.fraction  # pylint: disable=undefined-variable
            for truck_arrival_entry in TruckArrivalDistribution.select().order_by(  # pylint: disable=not-an-iterable
                TruckArrivalDistribution.hour_in_the_week
            )
        }

    @classmethod
    def set_distribution(cls, truck_arrivals: dict[int, float]):
        cls._verify_truck_arrival_distribution(truck_arrivals)
        TruckArrivalDistribution.delete().execute()
        for hour_in_the_week, fraction in truck_arrivals.items():
            TruckArrivalDistribution.create(
                fraction=fraction, hour_in_the_week=hour_in_the_week
            ).save()
