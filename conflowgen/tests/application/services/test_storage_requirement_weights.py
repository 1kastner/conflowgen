import unittest
from unittest import mock

from conflowgen.application.services.storage_requirement_weights import (
    get_storage_requirement_weights,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement


class TestStorageRequirementWeights(unittest.TestCase):
    def test_container_and_teu_weights_are_weighted_by_length(self):
        lengths = {
            length: 0.5 if length in (ContainerLength.twenty_feet, ContainerLength.forty_feet) else 0.0
            for length in ContainerLength
        }
        storage = {
            length: {
                requirement: float(requirement == (
                    StorageRequirement.standard if length == ContainerLength.twenty_feet else StorageRequirement.reefer
                ))
                for requirement in StorageRequirement
            }
            for length in ContainerLength
        }
        with mock.patch(
            "conflowgen.application.services.storage_requirement_weights."
            "ContainerLengthDistributionRepository.get_distribution", return_value=lengths,
        ), mock.patch(
            "conflowgen.application.services.storage_requirement_weights."
            "StorageRequirementDistributionRepository.get_distribution", return_value=storage,
        ):
            weights = get_storage_requirement_weights()

        self.assertAlmostEqual(weights[StorageRequirement.standard].containers, 0.5)
        self.assertAlmostEqual(weights[StorageRequirement.standard].teu, 0.5)
        self.assertAlmostEqual(weights[StorageRequirement.reefer].containers, 0.5)
        self.assertAlmostEqual(weights[StorageRequirement.reefer].teu, 1.0)
        self.assertEqual(weights[StorageRequirement.empty].containers, 0)
        self.assertEqual(weights[StorageRequirement.empty].teu, 0)
        self.assertAlmostEqual(sum(weight.containers for weight in weights.values()), 1)
        self.assertAlmostEqual(sum(weight.teu for weight in weights.values()), 1.5)
