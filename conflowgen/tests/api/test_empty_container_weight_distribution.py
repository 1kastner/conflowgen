import unittest

from conflowgen.api.container_weight_distribution_manager import (
    ContainerWeightDistributionManager,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.empty_container_weight import (
    EmptyContainerWeight,
)
from conflowgen.domain_models.distribution_seeders.empty_container_weight_seeder import (
    seed,
)
from conflowgen.domain_models.distribution_validators import (
    DistributionElementIsMissingException,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestEmptyContainerWeightDistribution(unittest.TestCase):
    def setUp(self) -> None:
        database = setup_sqlite_in_memory_db()
        database.create_tables([EmptyContainerWeight])
        seed()
        self.manager = ContainerWeightDistributionManager()

    def test_get_default_distribution(self) -> None:
        distribution = self.manager.get_empty_container_weight_distribution()
        self.assertEqual(distribution[ContainerLength.twenty_feet], 2)
        self.assertEqual(distribution[ContainerLength.forty_feet], 4)

    def test_set_and_get_distribution(self) -> None:
        distribution = {
            ContainerLength.twenty_feet: 3,
            ContainerLength.forty_feet: 5,
            ContainerLength.forty_five_feet: 6,
            ContainerLength.other: 7,
        }
        self.manager.set_empty_container_weight_distribution(distribution)
        self.assertEqual(self.manager.get_empty_container_weight_distribution(), distribution)

    def test_rejects_incomplete_distribution(self) -> None:
        with self.assertRaises(DistributionElementIsMissingException):
            self.manager.set_empty_container_weight_distribution({ContainerLength.twenty_feet: 3})
