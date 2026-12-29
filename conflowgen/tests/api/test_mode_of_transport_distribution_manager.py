import unittest
from copy import deepcopy
from typing import ClassVar
from unittest.mock import patch

from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_seeders import (
    mode_of_transport_distribution_seeder,
)
from conflowgen.domain_models.distribution_validators import (
    DistributionElementIsInvalidException,
    DistributionElementIsMissingException,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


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


class TestModeOfTransportDistributionManagerIntegration(unittest.TestCase):
    def setUp(self) -> None:
        sqlite_db = setup_sqlite_in_memory_db()
        self.addCleanup(sqlite_db.close)
        sqlite_db.create_tables([ModeOfTransportDistribution])
        mode_of_transport_distribution_seeder.seed()
        self.manager = ModeOfTransportDistributionManager()

    def test_seeded_distribution_is_complete_and_normalized(self) -> None:
        distribution = self.manager.get_mode_of_transport_distribution()

        self.assertEqual(set(distribution), set(ModeOfTransport))
        for row in distribution.values():
            self.assertEqual(set(row), set(ModeOfTransport))
            for value in row.values():
                self.assertGreaterEqual(value, 0)
                self.assertLessEqual(value, 1)
            self.assertAlmostEqual(sum(row.values()), 1)

    def test_set_normalizes_and_persists_distribution(self) -> None:
        weights = {
            ModeOfTransport.truck: 1,
            ModeOfTransport.train: 2,
            ModeOfTransport.feeder: 3,
            ModeOfTransport.deep_sea_vessel: 4,
            ModeOfTransport.barge: 5,
        }
        distribution = {mode: weights.copy() for mode in ModeOfTransport}

        self.manager.set_mode_of_transport_distribution(distribution)

        expected = {
            mode: {picked_up_by: weight / 15 for picked_up_by, weight in weights.items()}
            for mode in ModeOfTransport
        }
        self.assertEqual(self.manager.get_mode_of_transport_distribution(), expected)

    def test_set_casts_string_keys_on_both_levels(self) -> None:
        distribution = {
            delivered_by.value: {picked_up_by.value: 0.2 for picked_up_by in ModeOfTransport}
            for delivered_by in ModeOfTransport
        }

        self.manager.set_mode_of_transport_distribution(distribution)

        expected = {
            delivered_by: {picked_up_by: 0.2 for picked_up_by in ModeOfTransport}
            for delivered_by in ModeOfTransport
        }
        self.assertEqual(self.manager.get_mode_of_transport_distribution(), expected)

    def test_set_rejects_missing_top_level_key(self) -> None:
        distribution = deepcopy(TestModeOfTransportDistributionManager.SAMPLE_DISTRIBUTION)
        del distribution[ModeOfTransport.feeder]

        with self.assertRaises(DistributionElementIsMissingException):
            self.manager.set_mode_of_transport_distribution(distribution)

    def test_set_rejects_missing_nested_key(self) -> None:
        distribution = deepcopy(TestModeOfTransportDistributionManager.SAMPLE_DISTRIBUTION)
        del distribution[ModeOfTransport.feeder][ModeOfTransport.train]

        with self.assertRaises(DistributionElementIsMissingException) as context:
            self.manager.set_mode_of_transport_distribution(distribution)

        self.assertIn("examining the dependent variable 'feeder'", str(context.exception))

    def test_set_rejects_wrong_top_level_enum(self) -> None:
        distribution = deepcopy(TestModeOfTransportDistributionManager.SAMPLE_DISTRIBUTION)
        distribution[ContainerLength.twenty_feet] = distribution.pop(ModeOfTransport.feeder)

        with self.assertRaises(DistributionElementIsInvalidException) as context:
            self.manager.set_mode_of_transport_distribution(distribution)

        self.assertEqual(
            "Element '20 feet' could not be casted to type '<enum 'ModeOfTransport'>'",
            str(context.exception),
        )
