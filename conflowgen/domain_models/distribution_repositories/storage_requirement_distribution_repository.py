import math

from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.storage_requirement_distribution import (
    StorageRequirementDistribution,
)
from conflowgen.exceptions import ContainerLengthMissingException


class StorageRequirementMissingException(Exception):
    """Raised when a storage requirement is missing from the distribution."""


class SumOfProbabilitiesUnequalOneException(Exception):
    """Raised when the storage requirement probabilities do not sum to 1."""


class StorageRequirementDistributionRepository:
    @staticmethod
    def _validate(distribution: dict[ContainerLength, dict[StorageRequirement, float]]):
        if not set(ContainerLength) == set(distribution.keys()):
            raise ContainerLengthMissingException(
                set(ContainerLength) - set(distribution.keys())
            )
        for distribution_for_length in distribution.values():
            if not set(StorageRequirement) == set(distribution_for_length.keys()):
                raise StorageRequirementMissingException(
                    set(StorageRequirement) - set(distribution_for_length.keys())
                )
            sum_of_probabilities = sum(distribution_for_length.values())
            if not math.isclose(sum_of_probabilities, 1):
                raise SumOfProbabilitiesUnequalOneException(sum_of_probabilities)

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
        cls._validate(distribution)
        return distribution

    def set_distribution(
        self, distributions: dict[ContainerLength, dict[StorageRequirement, float]]
    ) -> None:
        self._validate(distributions)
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
