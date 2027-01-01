from __future__ import annotations

from typing import NamedTuple

from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.storage_requirement_distribution_repository import (
    StorageRequirementDistributionRepository,
)


class StorageRequirementWeights(NamedTuple):
    """Container fraction and expected TEU contribution."""

    containers: float
    teu: float


def get_storage_requirement_weights() -> dict[StorageRequirement, StorageRequirementWeights]:
    """Return container fractions and unnormalized TEU weights by storage requirement."""
    lengths = ContainerLengthDistributionRepository.get_distribution()
    storage = StorageRequirementDistributionRepository.get_distribution()
    container_weights = {
        requirement: sum(lengths[length] * storage[length][requirement] for length in ContainerLength)
        for requirement in StorageRequirement
    }
    teu_weights = {
        requirement: sum(
            lengths[length] * storage[length][requirement] * ContainerLength.get_teu_factor(length)
            for length in ContainerLength
        )
        for requirement in StorageRequirement
    }
    return {
        requirement: StorageRequirementWeights(container_weights[requirement], teu_weights[requirement])
        for requirement in StorageRequirement
    }
