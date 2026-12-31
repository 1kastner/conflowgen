from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.empty_container_weight import (
    EmptyContainerWeight,
)


class EmptyContainerWeightRepository:
    """Persists the fixed weight category used for empty containers."""

    @staticmethod
    def get_distribution() -> dict[ContainerLength, int]:
        return {
            entry.container_length: entry.weight_category
            for entry in EmptyContainerWeight.select()
        }

    @staticmethod
    def set_distribution(distribution: dict[ContainerLength, int]) -> None:
        if set(distribution) != set(ContainerLength):
            missing_lengths = set(ContainerLength) - set(distribution)
            extra_lengths = set(distribution) - set(ContainerLength)
            raise ValueError(
                f"Expected one empty-container weight per length; missing: {missing_lengths}, extra: {extra_lengths}"
            )
        if any(not isinstance(weight, int) or weight < 0 for weight in distribution.values()):
            raise ValueError("Empty-container weight categories must be non-negative integers.")
        with EmptyContainerWeight._meta.database.atomic():
            EmptyContainerWeight.delete().execute()
            for length, weight in distribution.items():
                EmptyContainerWeight.create(container_length=length, weight_category=weight)
