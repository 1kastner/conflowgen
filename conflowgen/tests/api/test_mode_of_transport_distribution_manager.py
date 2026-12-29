import unittest
from typing import ClassVar
from unittest.mock import patch

from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


class TestModeOfTransportDistributionManager(unittest.TestCase):
    SAMPLE_DISTRIBUTION: ClassVar[
        dict[ModeOfTransport, dict[ModeOfTransport, float]]
    ] = {
        delivered_by: {
            picked_up_by: 0.2
            for picked_up_by in ModeOfTransport
        }
        for delivered_by in ModeOfTransport
    }

    def setUp(self) -> None:
        repository_patcher = patch(
            "conflowgen.api.mode_of_transport_distribution_manager."
            "ModeOfTransportDistributionRepository"
        )
        self.addCleanup(repository_patcher.stop)
        repository_class = repository_patcher.start()
        self.repository = repository_class.return_value
        self.manager = ModeOfTransportDistributionManager()

    def test_get_mode_of_transport_distribution(self) -> None:
        self.repository.get_distribution.return_value = self.SAMPLE_DISTRIBUTION

        distribution = self.manager.get_mode_of_transport_distribution()

        self.repository.get_distribution.assert_called_once_with()
        self.assertEqual(distribution, self.SAMPLE_DISTRIBUTION)

    def test_set_mode_of_transport_distribution(self) -> None:
        sanitized_distribution = {
            delivered_by: {
                picked_up_by: 0.25
                for picked_up_by in ModeOfTransport
            }
            for delivered_by in ModeOfTransport
        }

        with (
            patch.object(
                self.manager,
                "_normalize_and_validate_distribution_with_one_dependent_variable",
                return_value=sanitized_distribution,
            ) as normalize_and_validate,
            patch(
                "conflowgen.api.mode_of_transport_distribution_manager."
                "DataSummariesCache.reset_cache"
            ) as reset_cache,
        ):
            self.manager.set_mode_of_transport_distribution(
                self.SAMPLE_DISTRIBUTION
            )

        normalize_and_validate.assert_called_once_with(
            self.SAMPLE_DISTRIBUTION,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        self.repository.set_mode_of_transport_distributions.assert_called_once_with(
            sanitized_distribution
        )
        reset_cache.assert_called_once_with()
