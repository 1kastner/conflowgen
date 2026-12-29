import datetime
import unittest

import numpy as np

from conflowgen.application.services.inbound_and_outbound_vehicle_capacity_calculator_service import (
    InboundAndOutboundVehicleCapacityCalculatorService,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestInboundAndOutboundVehicleCapacityCalculatorService(unittest.TestCase):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.addCleanup(self.sqlite_db.close)
        self.sqlite_db.create_tables(
            [Schedule, ModeOfTransportDistribution, ContainerLengthDistribution]
        )

        mode_distributions = {
            delivering_vehicle_type: {
                picking_up_vehicle_type: 0
                for picking_up_vehicle_type in ModeOfTransport
            }
            for delivering_vehicle_type in ModeOfTransport
        }
        for vehicle_type in ModeOfTransport:
            mode_distributions[vehicle_type][vehicle_type] = 1
        mode_distributions[ModeOfTransport.feeder][ModeOfTransport.feeder] = 0.75
        mode_distributions[ModeOfTransport.feeder][ModeOfTransport.truck] = 0.25
        ModeOfTransportDistributionRepository.set_mode_of_transport_distributions(
            mode_distributions
        )
        ContainerLengthDistributionRepository.set_distribution(
            {
                container_length: (
                    1 if container_length == ContainerLength.twenty_feet else 0
                )
                for container_length in ContainerLength
            }
        )

        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=120,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )

    def test_inbound_capacity_includes_scheduled_arrivals_and_truck_share(self):
        capacity = (
            InboundAndOutboundVehicleCapacityCalculatorService.get_inbound_capacity_of_vehicles(
                datetime.date(2025, 1, 1), datetime.date(2025, 1, 8)
            )
        )

        self.assertEqual(capacity.teu[ModeOfTransport.feeder], 200)
        self.assertEqual(capacity.containers[ModeOfTransport.feeder], 200)
        self.assertEqual(capacity.teu[ModeOfTransport.truck], 50)
        self.assertEqual(capacity.containers[ModeOfTransport.truck], 50)
        self.assertEqual(capacity.teu[ModeOfTransport.train], 0)

    def test_outbound_capacity_applies_vehicle_cap_and_unlimited_truck_maximum(self):
        capacity = (
            InboundAndOutboundVehicleCapacityCalculatorService.get_outbound_capacity_of_vehicles(
                datetime.date(2025, 1, 1),
                datetime.date(2025, 1, 8),
                transportation_buffer=0.5,
            )
        )

        self.assertEqual(capacity.used.teu[ModeOfTransport.feeder], 200)
        self.assertEqual(capacity.maximum.teu[ModeOfTransport.feeder], 240)
        self.assertEqual(capacity.used.teu[ModeOfTransport.truck], 50)
        self.assertTrue(np.isnan(capacity.maximum.teu[ModeOfTransport.truck]))
