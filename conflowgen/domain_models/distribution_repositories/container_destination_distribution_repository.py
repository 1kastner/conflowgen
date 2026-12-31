from __future__ import annotations

from conflowgen.domain_models.distribution_validators import (
    DistributionProbabilityOutOfRangeException,
    validate_distribution_values_as_frequencies,
)
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule


class ContainerDestinationDistributionRepository:
    @staticmethod
    def _get_fraction(belongs_to_schedule: Schedule, destination_name: str) -> float:
        """Loads the fraction of the destination for the given destination if one is associated with the schedule."""

        assert belongs_to_schedule is not None
        assert destination_name is not None

        destination_entry = Destination.get(
            (Destination.belongs_to_schedule == belongs_to_schedule)
            & (Destination.destination_name == destination_name)
        )
        fraction = destination_entry.fraction

        return fraction

    @classmethod
    def get_distribution(cls) -> dict[Schedule, dict[Destination, float]]:
        """Loads a distribution for all schedules that have destinations associated with them"""
        distributions = {
            schedule: {
                destination: cls._get_fraction(
                    schedule,  # pylint: disable=undefined-variable
                    destination.destination_name,  # pylint: disable=undefined-variable
                )
                for destination in Destination.select().where(  # pylint: disable=not-an-iterable
                    Destination.belongs_to_schedule == schedule
                )
            }
            for schedule in Schedule.select()
        }

        # clean all entries for which no distribution exists
        for schedule, distribution in list(distributions.items()):
            if not distribution:
                del distributions[schedule]

        return distributions

    def set_distribution(
        self, distribution: dict[Schedule, dict[Destination, float]]
    ) -> None:
        """Sets the distribution for all schedules that have destinations associated with them"""
        for schedule, destination_distribution in distribution.items():
            validate_distribution_values_as_frequencies(
                destination_distribution, context=str(schedule)
            )
            for destination, fraction in destination_distribution.items():
                if fraction <= 0:
                    raise DistributionProbabilityOutOfRangeException(
                        "A destination fraction must be greater than 0 "
                        f"but destination '{destination.destination_name}' for "
                        f"schedule '{schedule}' had fraction {fraction}."
                    )
        for destination_distribution in distribution.values():
            for destination, fraction in destination_distribution.items():
                destination.fraction = fraction
                destination.save()
