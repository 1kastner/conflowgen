import math

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.exceptions import ContainerLengthMissingException


class ContainerLengthDistributionTableWithDuplicatesException(Exception):
    """Raised when the container length distribution contains duplicate entries."""


class ContainerLengthProportionOutOfRangeException(Exception):
    """Raised when a container length proportion is not between 0 and 1."""


class ContainerLengthProportionsUnequalOneException(Exception):
    """Raised when the container length proportions do not sum to 1."""


class ContainerLengthDistributionRepository:
    @staticmethod
    def _verify_container_lengths(container_lengths: dict[ContainerLength, float]):
        for container_length in ContainerLength:
            if container_length not in container_lengths:
                raise ContainerLengthMissingException(container_length)
            container_length_proportion = container_lengths[container_length]
            if not (0 <= container_length_proportion <= 1):
                raise ContainerLengthProportionOutOfRangeException(
                    container_length_proportion
                )
        sum_of_all_proportions = sum(container_lengths.values())
        if not math.isclose(sum_of_all_proportions, 1):
            raise ContainerLengthProportionsUnequalOneException(sum_of_all_proportions)

    @classmethod
    def get_distribution(cls) -> dict[ContainerLength, float]:
        return {
            container_length_distribution_entry.container_length:  # pylint: disable=undefined-variable
            container_length_distribution_entry.fraction  # pylint: disable=undefined-variable
            for container_length_distribution_entry in ContainerLengthDistribution.select()
        }

    @classmethod
    def set_distribution(cls, container_lengths: dict[ContainerLength, float]):
        cls._verify_container_lengths(container_lengths)
        ContainerLengthDistribution.delete().execute()
        for container_length, fraction in container_lengths.items():
            ContainerLengthDistribution.create(
                container_length=container_length, fraction=fraction
            ).save()

    @classmethod
    @DataSummariesCache.cache_result
    def get_teu_factor(cls) -> float:
        """
        Calculates and returns the TEU factor based on the container length distribution.
        """
        # Loop through container lengths and calculate weighted average of all container lengths
        container_length_weighted_average = 0.0
        container_length_distribution = cls.get_distribution()
        for container_length, fraction in container_length_distribution.items():
            container_length_weighted_average += (
                ContainerLength.get_teu_factor(container_length) * fraction
            )
        assert (
            0
            < container_length_weighted_average
            < ContainerLength.get_maximum_teu_factor()
        )
        return container_length_weighted_average
