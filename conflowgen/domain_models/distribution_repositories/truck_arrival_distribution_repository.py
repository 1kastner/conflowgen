from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_validators import (
    DistributionElementIsInvalidException,
    validate_distribution_with_no_dependent_variables,
)


class TruckArrivalDistributionRepository:
    @classmethod
    def get_distribution(cls) -> dict[float, float]:
        return {
            truck_arrival_entry.hour_in_the_week:  # pylint: disable=undefined-variable
            truck_arrival_entry.fraction  # pylint: disable=undefined-variable
            for truck_arrival_entry in TruckArrivalDistribution.select().order_by(  # pylint: disable=not-an-iterable
                TruckArrivalDistribution.hour_in_the_week
            )
        }

    @classmethod
    def set_distribution(cls, truck_arrivals: dict[float, float]):
        truck_arrivals = validate_distribution_with_no_dependent_variables(
            truck_arrivals, float, values_are_frequencies=True
        )
        for hour_in_the_week in truck_arrivals:
            if not 0 <= hour_in_the_week < 168:
                raise DistributionElementIsInvalidException(
                    f"Hour in the week must be at least 0 and less than 168: {hour_in_the_week}"
                )
        TruckArrivalDistribution.delete().execute()
        for hour_in_the_week, fraction in truck_arrivals.items():
            TruckArrivalDistribution.create(
                fraction=fraction, hour_in_the_week=hour_in_the_week
            ).save()
