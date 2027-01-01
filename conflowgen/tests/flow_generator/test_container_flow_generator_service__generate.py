import datetime
import random
import unittest
from unittest.mock import patch

from peewee import Model

from conflowgen import ContainerFlowGenerationManager, PortCallManager
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.models.random_seed_store import RandomSeedStore
from conflowgen.application.repositories.container_flow_generation_properties_repository import (
    ContainerFlowGenerationPropertiesRepository,
)
from conflowgen.application.repositories.random_seed_store_repository import (
    RandomSeedStoreRepository,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.database_connection.random_order import (
    RANDOM_ORDER_SEED_ATTR,
    set_random_order_seed,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_models.container_dwell_time_distribution import (
    ContainerDwellTimeDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_models.storage_requirement_distribution import (
    StorageRequirementDistribution,
)
from conflowgen.domain_models.distribution_seeders import (
    container_dwell_time_distribution_seeder,
    mode_of_transport_distribution_seeder,
    seed_all_distributions,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.domain_models.vehicle import LargeScheduledVehicle, Truck
from conflowgen.flow_generator.container_flow_generation_service import (
    ContainerFlowGenerationService,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db
from conflowgen.tools.distribution_approximator import DistributionApproximator


class TestContainerFlowGeneratorService__generate(unittest.TestCase):  # pylint: disable=invalid-name
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                ContainerFlowGenerationProperties,
                ModeOfTransportDistribution,
                Schedule,
                StorageRequirementDistribution,
                ContainerDwellTimeDistribution,
                RandomSeedStore,
            ]
        )
        mode_of_transport_distribution_seeder.seed()
        container_dwell_time_distribution_seeder.seed()

        container_flow_generation_properties_manager = (
            ContainerFlowGenerationPropertiesRepository()
        )
        properties = container_flow_generation_properties_manager.get_container_flow_generation_properties()
        properties.name = "Demo file"
        properties.start_date = datetime.datetime.now().date()
        properties.end_date = datetime.datetime.now().date() + datetime.timedelta(
            days=21
        )
        container_flow_generation_properties_manager.set_container_flow_generation_properties(
            properties
        )

        self.container_flow_generator_service = ContainerFlowGenerationService()

    def test_happy_path_no_mocking(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()
        port_call_manager = PortCallManager()
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeeder",
            vehicle_arrives_at=datetime.date(2021, 7, 9),
            vehicle_arrives_at_time=datetime.time(11),
            average_vehicle_capacity=800,
            average_inbound_container_volume=100,
            next_destinations=None,
        )
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="TestDeepSeaVessel",
            vehicle_arrives_at=datetime.date(2021, 7, 9),
            vehicle_arrives_at_time=datetime.time(11),
            average_vehicle_capacity=800,
            average_inbound_container_volume=100,
            next_destinations=None,
        )
        self.container_flow_generator_service.generate()

    def test_nothing_to_do(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()
        self.container_flow_generator_service.generate()

    def test_generation_reseeds_distribution_approximator(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()
        self.addCleanup(
            setattr,
            DistributionApproximator,
            "class_level_seeded_random",
            DistributionApproximator.class_level_seeded_random,
        )
        seed_repository = RandomSeedStoreRepository()
        seed_repository.fix_random_seed("DistributionApproximator__class", 42)
        DistributionApproximator.class_level_seeded_random = random.Random(7)
        results = []

        def create_samples():
            results.append(
                [
                    tuple(
                        DistributionApproximator.from_distribution(
                            {"a": 0.5, "b": 0.5}, 1
                        ).target_distribution
                    )
                    for _ in range(32)
                ]
            )

        with patch.object(
            self.container_flow_generator_service.large_scheduled_vehicle_creation_service,
            "create",
            side_effect=create_samples,
        ):
            self.container_flow_generator_service.generate()
            self.container_flow_generator_service.generate()
            seed_repository.fix_random_seed("DistributionApproximator__class", 43)
            self.container_flow_generator_service.generate()

        self.assertEqual(results[0], results[1])
        self.assertNotEqual(results[0], results[2])

    def test_happy_path_no_mocking_with_ramp_up_and_ramp_down(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()

        container_flow_generation_properties_manager = (
            ContainerFlowGenerationPropertiesRepository()
        )
        properties: ContainerFlowGenerationProperties = (
            container_flow_generation_properties_manager.get_container_flow_generation_properties()
        )
        properties.ramp_up_period = 5
        properties.ramp_down_period = 5
        container_flow_generation_properties_manager.set_container_flow_generation_properties(
            properties
        )

        port_call_manager = PortCallManager()
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeeder",
            vehicle_arrives_at=properties.start_date + datetime.timedelta(days=3),
            vehicle_arrives_at_time=datetime.time(11),
            average_vehicle_capacity=800,
            average_inbound_container_volume=50,
            next_destinations=None,
        )
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="TestDeepSeaVessel2",
            vehicle_arrives_at=properties.end_date - datetime.timedelta(days=2),
            vehicle_arrives_at_time=datetime.time(11),
            average_vehicle_capacity=12000,
            average_inbound_container_volume=100,
            next_destinations=None,
        )
        self.container_flow_generator_service.generate()

        # Vehicle 1 - inbound during ramp-up untouched
        number_containers_during_ramp_up = (
            Container.select()
            .where(Container.delivered_by == ModeOfTransport.feeder)
            .count()
        )
        self.assertLess(number_containers_during_ramp_up, 100)
        self.assertGreater(number_containers_during_ramp_up, 50)

        # Vehicle 2 - inbound volume during ramp-down throttled
        number_containers_during_ramp_down = (
            Container.select()
            .where(Container.delivered_by == ModeOfTransport.deep_sea_vessel)
            .count()
        )
        self.assertLess(number_containers_during_ramp_down, 150)
        self.assertGreater(number_containers_during_ramp_down, 50)

    def test_demo_scenario_reuses_fixed_random_seeds(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()
        set_random_order_seed(self.sqlite_db, 123)
        self.addCleanup(
            setattr,
            DistributionApproximator,
            "class_level_seeded_random",
            DistributionApproximator.class_level_seeded_random,
        )

        seed_names = (
            "ContainerFactory",
            "AllocateSpaceForContainersDeliveredByTruckService",
            "LargeScheduledVehicleForOnwardTransportationManager",
            "TruckForImportContainersManager",
            "TruckForExportContainersManager",
            "AssignDestinationToContainerService",
            "DistributionApproximator__",
            "DistributionApproximator__class",
        )
        seed_repository = RandomSeedStoreRepository()
        for seed_name in seed_names:
            seed_repository.fix_random_seed(seed_name, 42)

        self._add_demo_services()
        service = ContainerFlowGenerationService()

        def run_and_snapshot():
            service.generate()
            return self._snapshot_container_flow()

        first_run = run_and_snapshot()
        self.assertTrue(ContainerFlowGenerationManager().container_flow_data_is_up_to_date())
        self.assertEqual(LargeScheduledVehicle.select().count(), 9)
        self.assertGreater(Container.select().count(), 0)
        self.assertGreater(Truck.select().count(), 0)
        self.assertGreater(
            Container.select().where(Container.destination.is_null(False)).count(), 0
        )
        second_run = run_and_snapshot()

        self.assertEqual(first_run, second_run)

    def test_passed_seed_overrides_stored_seeds(self):
        create_tables(self.sqlite_db)
        seed_all_distributions()
        self._add_demo_services()
        service = ContainerFlowGenerationService()

        def stored_seeds():
            return {entry.name: (entry.random_seed, entry.is_random) for entry in RandomSeedStore.select()}

        seeds_before = stored_seeds()

        def run_and_snapshot(seed, random_order_bits):
            set_random_order_seed(self.sqlite_db, random_order_bits)
            service.generate(seed=seed)
            self.assertEqual(getattr(self.sqlite_db, RANDOM_ORDER_SEED_ATTR), random_order_bits)
            return self._snapshot_container_flow()

        first_run = run_and_snapshot(1, 123)

        self.assertEqual(first_run, run_and_snapshot(1, 456))
        self.assertNotEqual(first_run, run_and_snapshot(2, 123))
        self.assertEqual(stored_seeds(), seeds_before)

    @staticmethod
    def _add_demo_services():
        properties_repository = ContainerFlowGenerationPropertiesRepository()
        properties = properties_repository.get_container_flow_generation_properties()
        properties.start_date = datetime.date(2030, 1, 1)
        properties.end_date = datetime.date(2030, 1, 22)
        properties_repository.set_container_flow_generation_properties(properties)

        port_call_manager = PortCallManager()
        for vehicle_type, service_name, arrival_date, arrival_time, capacity, volume, destinations in (
            (
                ModeOfTransport.feeder,
                "TestFeeder",
                datetime.date(2030, 1, 3),
                datetime.time(11),
                800,
                100,
                [("DEBRV", 0.4), ("RULED", 0.6)],
            ),
            (
                ModeOfTransport.train,
                "TestTrain",
                datetime.date(2030, 1, 4),
                datetime.time(17),
                90,
                90,
                None,
            ),
            (
                ModeOfTransport.deep_sea_vessel,
                "TestDeepSeaVessel",
                datetime.date(2030, 1, 5),
                datetime.time(19),
                16000,
                150,
                [("ZADUR", 0.3), ("CNSHG", 0.7)],
            ),
        ):
            port_call_manager.add_service_that_calls_terminal(
                vehicle_type=vehicle_type,
                service_name=service_name,
                vehicle_arrives_at=arrival_date,
                vehicle_arrives_at_time=arrival_time,
                average_vehicle_capacity=capacity,
                average_inbound_container_volume=volume,
                next_destinations=destinations,
            )

    @staticmethod
    def _snapshot_container_flow():
        def snapshot_record(record):
            return tuple(
                (field.name, snapshot_value(getattr(record, field.name)))
                for field in record._meta.sorted_fields
                if not field.primary_key
            )

        def snapshot_value(value):
            if isinstance(value, Model):
                return snapshot_record(value)
            return value

        return tuple(
            tuple(sorted((snapshot_record(record) for record in model.select()), key=repr))
            for model in (Container, LargeScheduledVehicle, Truck)
        )
