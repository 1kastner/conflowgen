import unittest

from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.container_weight_distribution import (
    ContainerWeightDistribution,
)


class TestContainerLengthDistribution(unittest.TestCase):
    def test_repr(self):
        distribution = ContainerLengthDistribution(
            container_length=ContainerLength.forty_feet,
            fraction=0.57,
        )

        self.assertEqual(
            repr(distribution),
            "<ContainerLengthDistribution length: 40 feet; fraction: 0.57>",
        )


class TestContainerWeightDistribution(unittest.TestCase):
    def test_repr(self):
        distribution = ContainerWeightDistribution(
            container_length=ContainerLength.twenty_feet,
            weight_category=20,
            fraction=0.25,
        )

        self.assertEqual(
            repr(distribution),
            "<ContainerWeightDistributionEntry length: 20 feet; weight: 20; fraction: 0.25>",
        )
