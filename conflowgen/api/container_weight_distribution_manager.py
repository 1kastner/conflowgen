
from conflowgen.api import AbstractDistributionManager
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_repositories.container_weight_distribution_repository import (
    ContainerWeightDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.empty_container_weight_repository import (
    EmptyContainerWeightRepository,
)


class ContainerWeightDistributionManager(AbstractDistributionManager):
    """
    This is the interface to set and get the container weight distribution.
    With the help of this distribution, the weight of each container is drawn.
    The default distribution is presented in the section
    `Container Weight Distribution <notebooks/input_distributions.ipynb#Container-Weight-Distribution>`_.
    """

    def __init__(self):
        self.container_weight_repository = ContainerWeightDistributionRepository()
        self.empty_container_weight_repository = EmptyContainerWeightRepository()

    def get_container_weight_distribution(
        self,
    ) -> dict[ContainerLength, dict[int, float]]:
        """
        Returns:
            The distribution of container weights. Each length is assigned its frequency of showing up.
        """
        return self.container_weight_repository.get_distribution()

    def set_container_weight_distribution(
        self, container_weights: dict[ContainerLength, dict[int, float]]
    ) -> None:
        """
        Set the assumed global distribution of container weights.

        Args:
            container_weights: The distribution of container weights for the respective container lengths.
        """
        sanitized_distribution = (
            self._normalize_and_validate_distribution_with_one_dependent_variable(
                container_weights, ContainerLength, int, values_are_frequencies=True
            )
        )
        self.container_weight_repository.set_distribution(sanitized_distribution)
        DataSummariesCache.reset_cache()

    def get_empty_container_weight_distribution(self) -> dict[ContainerLength, int]:
        """
        Returns:
            The weight classes for each container length.
        """
        return self.empty_container_weight_repository.get_distribution()

    def set_empty_container_weight_distribution(self, container_weights: dict[ContainerLength, int]) -> None:
        """
        Set the (constant) container weight class for each container length.

        Args:
            container_weights: The weight class for each container length.
        """
        sanitized_distribution = (
            self._normalize_and_validate_distribution_without_dependent_variables(
                container_weights, ContainerLength, values_are_frequencies=False
            )
        )
        self.empty_container_weight_repository.set_distribution(sanitized_distribution)
        DataSummariesCache.reset_cache()
