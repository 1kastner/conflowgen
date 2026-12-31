from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.storage_requirement_distribution import (
    StorageRequirementDistribution,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)


class StorageRequirementDistributionRepository:
    @staticmethod
    def _get_fraction(
        container_length: ContainerLength, storage_requirement: StorageRequirement
    ) -> float:
        """Loads the fraction of containers."""

        entry = StorageRequirementDistribution.get(
            (StorageRequirementDistribution.container_length == container_length)
            & (
                StorageRequirementDistribution.storage_requirement
                == storage_requirement
            )
        )
        fraction = entry.fraction
        return fraction

    @classmethod
    def get_distribution(cls) -> dict[ContainerLength, dict[StorageRequirement, float]]:
        distribution = {
            container_length: {
                storage_requirement: cls._get_fraction(
                    container_length=container_length,
                    storage_requirement=storage_requirement,
                )
                for storage_requirement in StorageRequirement
            }
            for container_length in ContainerLength
        }
        return distribution

    def set_distribution(
        self, distributions: dict[ContainerLength, dict[StorageRequirement, float]]
    ) -> None:
        distributions = validate_distribution_with_one_dependent_variable(
            distributions, ContainerLength, StorageRequirement, values_are_frequencies=True, absolute_tolerance=0
        )
        StorageRequirementDistribution.delete().execute()
        for container_length, storage_requirement_distribution in distributions.items():
            for (
                storage_requirement,
                fraction,
            ) in storage_requirement_distribution.items():
                StorageRequirementDistribution.create(
                    container_length=container_length,
                    storage_requirement=storage_requirement,
                    fraction=fraction,
                ).save()
