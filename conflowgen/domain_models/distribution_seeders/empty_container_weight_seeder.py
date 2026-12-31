from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.empty_container_weight import (
    EmptyContainerWeight,
)

DEFAULT_EMPTY_CONTAINER_WEIGHT_DISTRIBUTION = {
    ContainerLength.twenty_feet: 2,
    ContainerLength.forty_feet: 4,
    ContainerLength.forty_five_feet: 4,
    ContainerLength.other: 4,
}


def seed() -> None:
    for container_length, weight_category in DEFAULT_EMPTY_CONTAINER_WEIGHT_DISTRIBUTION.items():
        EmptyContainerWeight.create(container_length=container_length, weight_category=weight_category)
