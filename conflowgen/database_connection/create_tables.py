from __future__ import annotations

import logging

import peewee

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.models.random_seed_store import RandomSeedStore
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
    TruckArrivalInformationForPickup,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.distribution_models.container_dwell_time_distribution import (
    ContainerDwellTimeDistribution,
)
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.container_weight_distribution import (
    ContainerWeightDistribution,
)
from conflowgen.domain_models.distribution_models.empty_container_weight import (
    EmptyContainerWeight,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_models.storage_requirement_distribution import (
    StorageRequirementDistribution,
)
from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import (
    Barge,
    DeepSeaVessel,
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)

logger = logging.getLogger("conflowgen")

ALL_MODELS: tuple[type[peewee.Model], ...] = (
    Schedule,
    Destination,
    LargeScheduledVehicle,
    DeepSeaVessel,
    Train,
    Feeder,
    Barge,
    Truck,
    Container,
    ModeOfTransportDistribution,
    ContainerWeightDistribution,
    EmptyContainerWeight,
    ContainerLengthDistribution,
    ContainerFlowGenerationProperties,
    TruckArrivalDistribution,
    TruckArrivalInformationForPickup,
    TruckArrivalInformationForDelivery,
    StorageRequirementDistribution,
    ContainerDwellTimeDistribution,
    RandomSeedStore,
)


def set_models_schema(schema: str | None) -> None:
    """Set the schema on all ConFlowGen models, or None for unqualified names."""
    for model in ALL_MODELS:
        model._meta.schema = schema  # pylint: disable=protected-access,no-member


def create_tables(sql_db_connection: peewee.Database) -> peewee.Database:
    logger.debug("Creating all tables...")
    with sql_db_connection.atomic():
        sql_db_connection.create_tables(list(ALL_MODELS))
    return sql_db_connection
