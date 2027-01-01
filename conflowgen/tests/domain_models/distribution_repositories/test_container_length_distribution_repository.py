import unittest

from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_seeders import (
    container_length_distribution_seeder,
)
from conflowgen.domain_models.distribution_validators import (
    DistributionProbabilitiesUnequalOneException,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestContainerLengthDistributionRepository(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        sqlite_db = setup_sqlite_in_memory_db()
        sqlite_db.create_tables([ContainerLengthDistribution])
        container_length_distribution_seeder.seed()

    def test_known_values_via_get_distribution(self):
        """Must be updated once the seeded values change"""
        distribution = ContainerLengthDistributionRepository.get_distribution()
        self.assertEqual(distribution[ContainerLength.twenty_feet], 0.4)
        self.assertEqual(distribution[ContainerLength.forty_feet], 0.57)
        self.assertEqual(distribution[ContainerLength.forty_five_feet], 0.029)
        self.assertEqual(distribution[ContainerLength.other], 0.001)

    def test_container_lengths_in_distribution(self):
        container_length_distribution = (
            ContainerLengthDistributionRepository.get_distribution()
        )
        self.assertIn(ContainerLength.twenty_feet, container_length_distribution.keys())
        self.assertIn(ContainerLength.forty_feet, container_length_distribution.keys())
        self.assertIn(
            ContainerLength.forty_five_feet, container_length_distribution.keys()
        )

    def test_distribution_sums_up_to_one_per_container_length(self):
        container_length_distribution = (
            ContainerLengthDistributionRepository.get_distribution()
        )
        sum_of_all_fractions = sum(container_length_distribution.values())
        self.assertAlmostEqual(
            sum_of_all_fractions,
            1,
            msg=f"All probabilities must sum to 1, but you only achieved {sum_of_all_fractions}",
        )

    def test_distribution_values_range_between_zero_to_one(self):
        container_length_distribution = (
            ContainerLengthDistributionRepository.get_distribution()
        )
        for container_length in ContainerLength:
            proportion = container_length_distribution[container_length]
            self.assertGreaterEqual(proportion, 0)
            self.assertLessEqual(proportion, 1)

    def test_happy_path(self) -> None:
        no_return = ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.5,
                ContainerLength.forty_feet: 0.5,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        self.assertIsNone(no_return)

    def test_set_uses_shared_sum_tolerance(self):
        original = ContainerLengthDistributionRepository.get_distribution()
        invalid = dict(original)
        invalid[ContainerLength.twenty_feet] -= 0.02
        with self.assertRaises(DistributionProbabilitiesUnequalOneException):
            ContainerLengthDistributionRepository.set_distribution(invalid)
        self.assertEqual(original, ContainerLengthDistributionRepository.get_distribution())
        within_tolerance = dict(original)
        within_tolerance[ContainerLength.twenty_feet] -= 0.005
        ContainerLengthDistributionRepository.set_distribution(within_tolerance)
        self.assertEqual(within_tolerance, ContainerLengthDistributionRepository.get_distribution())

    def test_set_twice(self) -> None:
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.5,
                ContainerLength.forty_feet: 0.5,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        no_return = ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.5,
                ContainerLength.forty_feet: 0.5,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        self.assertIsNone(no_return)

    def test_get_teu_factor_all_twenty_feet(self):
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 1,
                ContainerLength.forty_feet: 0,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()
        self.assertEqual(
            teu_factor, 1, "TEU factor should be 1 when all containers are 20 feet."
        )

    def test_get_teu_factor_when_half_of_containers_are_forty_feet(self):
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.5,
                ContainerLength.forty_feet: 0.5,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()
        self.assertEqual(
            teu_factor,
            1.5,
            "TEU factor should be 1.5 when half of the containers are 20 feet and half are 40 feet.",
        )

    def test_get_teu_factor_all_forty_feet(self) -> None:
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0,
                ContainerLength.forty_feet: 1,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        self.assertEqual(
            ContainerLengthDistributionRepository.get_teu_factor(),
            2,
            "TEU factor should be 2 when all containers are 40 feet.",
        )

    def test_get_teu_factor_all_forty_five_feet(self) -> None:
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0,
                ContainerLength.forty_feet: 0,
                ContainerLength.forty_five_feet: 1,
                ContainerLength.other: 0,
            }
        )
        self.assertEqual(
            ContainerLengthDistributionRepository.get_teu_factor(),
            2.25,
            "TEU factor should be 2.25 when all containers are 45 feet.",
        )
