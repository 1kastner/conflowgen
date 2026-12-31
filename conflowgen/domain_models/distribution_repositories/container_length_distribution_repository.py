from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_no_dependent_variables,
)


class ContainerLengthDistributionRepository:
    @classmethod
    def get_distribution(cls) -> dict[ContainerLength, float]:
        return {
            container_length_distribution_entry.container_length:  # pylint: disable=undefined-variable
            container_length_distribution_entry.fraction  # pylint: disable=undefined-variable
            for container_length_distribution_entry in ContainerLengthDistribution.select()
        }

    @classmethod
    def set_distribution(cls, container_lengths: dict[ContainerLength, float]):
        container_lengths = validate_distribution_with_no_dependent_variables(
            container_lengths, ContainerLength, values_are_frequencies=True, absolute_tolerance=0
        )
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
