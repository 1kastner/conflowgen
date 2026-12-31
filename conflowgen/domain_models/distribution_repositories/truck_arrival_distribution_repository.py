from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_no_dependent_variables,
)


class TruckArrivalDistributionRepository:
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
    def set_distribution(cls, truck_arrivals: dict[float, float]):
        validate_distribution_with_no_dependent_variables(
            truck_arrivals, float, values_are_frequencies=True
        )
        TruckArrivalDistribution.delete().execute()
        for hour_in_the_week, fraction in truck_arrivals.items():
            TruckArrivalDistribution.create(
                fraction=fraction, hour_in_the_week=hour_in_the_week
            ).save()
