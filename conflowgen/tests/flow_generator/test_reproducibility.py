from __future__ import annotations

import datetime
import tempfile
import unittest
from unittest.mock import MagicMock

import peewee

import conflowgen
from conflowgen.application.models.random_seed_store import RandomSeedStore
from conflowgen.application.repositories.random_seed_store_repository import (
    RandomSeedStoreRepository,
)
from conflowgen.database_connection.random_order import (
    POSTGRES_RANDOM_ORDER_SEED_NAME,
    RANDOM_ORDER_SEED_ATTR,
    SQLITE_RANDOM_ORDER_SEED_NAME,
    reload_random_order_seed,
)
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
    TruckArrivalInformationForPickup,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.vehicle import (
    Barge,
    DeepSeaVessel,
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)
from conflowgen.flow_generator.container_flow_generation_service import (
    ContainerFlowGenerationService,
)
from conflowgen.tools.distribution_approximator import DistributionApproximator

ALL_SQLITE_SEED_NAMES = (
    SQLITE_RANDOM_ORDER_SEED_NAME,
    "ContainerFactory",
    "DistributionApproximator__",
    "DistributionApproximator__class",
    "LargeScheduledVehicleForOnwardTransportationManager",
    "TruckForImportContainersManager",
    "TruckForExportContainersManager",
    "AllocateSpaceForContainersDeliveredByTruckService",
    "AssignDestinationToContainerService",
)


class TestContainerFlowReproducibility(unittest.TestCase):
    """Verify that identical inputs and fixed random seeds produce identical generated flows."""

    @staticmethod
    def _fix_all_seeds(seed_value: int) -> None:
        repository = RandomSeedStoreRepository()
        for seed_name in ALL_SQLITE_SEED_NAMES:
            repository.fix_random_seed(seed_name, seed_value)

    @staticmethod
    def _configure_scenario(
        *,
        reverse_distribution_insertion_order: bool = False,
    ) -> conflowgen.ContainerFlowGenerationManager:
        container_flow_generation_manager = conflowgen.ContainerFlowGenerationManager()
        container_flow_generation_manager.set_properties(
            name="Reproducibility test",
            start_date=datetime.date(2025, 1, 6),
            end_date=datetime.date(2025, 1, 20),
            ramp_up_period=datetime.timedelta(days=2),
            ramp_down_period=datetime.timedelta(days=2),
        )

        # Include a 1/3 split so DistributionApproximator.from_distribution exercises
        # rounding-loss sampling through DistributionApproximator__class.
        mode_of_transport_manager = conflowgen.ModeOfTransportDistributionManager()
        mode_distribution = mode_of_transport_manager.get_mode_of_transport_distribution()
        mode_distribution[ModeOfTransport.feeder] = {
            ModeOfTransport.truck: 1 / 3,
            ModeOfTransport.train: 1 / 3,
            ModeOfTransport.deep_sea_vessel: 1 / 3,
            ModeOfTransport.feeder: 0,
            ModeOfTransport.barge: 0,
        }
        mode_of_transport_manager.set_mode_of_transport_distribution(mode_distribution)

        if reverse_distribution_insertion_order:
            length_manager = conflowgen.ContainerLengthDistributionManager()
            length_distribution = length_manager.get_container_length_distribution()
            length_manager.set_container_length_distribution(
                dict(reversed(list(length_distribution.items())))
            )

            weight_manager = conflowgen.ContainerWeightDistributionManager()
            weight_distribution = weight_manager.get_container_weight_distribution()
            reversed_weight_distribution = {
                container_length: dict(reversed(list(weights.items())))
                for container_length, weights in reversed(
                    list(weight_distribution.items())
                )
            }
            weight_manager.set_container_weight_distribution(
                reversed_weight_distribution
            )

            truck_arrival_manager = conflowgen.TruckArrivalDistributionManager()
            truck_arrival_distribution = (
                truck_arrival_manager.get_truck_arrival_distribution()
            )
            truck_arrival_manager.set_truck_arrival_distribution(
                dict(reversed(list(truck_arrival_distribution.items())))
            )

        port_call_manager = conflowgen.PortCallManager()
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.feeder,
            service_name="FeederService1",
            vehicle_arrives_at=datetime.date(2025, 1, 6),
            vehicle_arrives_at_time=datetime.time(11, 0),
            average_vehicle_capacity=800,
            average_inbound_container_volume=100,
            next_destinations=[("DEBRV", 0.4), ("RULED", 0.6)],
        )
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="DeepSeaService1",
            vehicle_arrives_at=datetime.date(2025, 1, 7),
            vehicle_arrives_at_time=datetime.time(19, 0),
            average_vehicle_capacity=16000,
            average_inbound_container_volume=150,
            next_destinations=[("ZADUR", 0.3), ("CNSHG", 0.7)],
        )
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.train,
            service_name="TrainService1",
            vehicle_arrives_at=datetime.date(2025, 1, 8),
            vehicle_arrives_at_time=datetime.time(17, 0),
            average_vehicle_capacity=90,
            average_inbound_container_volume=60,
            next_destinations=[("DEHAM", 0.5), ("DEMUC", 0.5)],
        )
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.barge,
            service_name="BargeService1",
            vehicle_arrives_at=datetime.date(2025, 1, 9),
            vehicle_arrives_at_time=datetime.time(8, 0),
            average_vehicle_capacity=120,
            average_inbound_container_volume=60,
            next_destinations=None,
        )

        return container_flow_generation_manager

    @staticmethod
    def _take_generated_data_snapshot() -> dict[str, list[dict]]:
        return {
            "containers": list(Container.select().order_by(Container.id).dicts()),
            "large_scheduled_vehicles": list(
                LargeScheduledVehicle.select()
                .order_by(LargeScheduledVehicle.id)
                .dicts()
            ),
            "deep_sea_vessels": list(
                DeepSeaVessel.select()
                .order_by(DeepSeaVessel.id)  # pylint: disable=no-member
                .dicts()
            ),
            "feeders": list(
                Feeder.select()
                .order_by(Feeder.id)  # pylint: disable=no-member
                .dicts()
            ),
            "barges": list(
                Barge.select()
                .order_by(Barge.id)  # pylint: disable=no-member
                .dicts()
            ),
            "trains": list(
                Train.select()
                .order_by(Train.id)  # pylint: disable=no-member
                .dicts()
            ),
            "trucks": list(Truck.select().order_by(Truck.id).dicts()),
            "truck_delivery_info": list(
                TruckArrivalInformationForDelivery.select()
                .order_by(TruckArrivalInformationForDelivery.id)
                .dicts()
            ),
            "truck_pickup_info": list(
                TruckArrivalInformationForPickup.select()
                .order_by(TruckArrivalInformationForPickup.id)
                .dicts()
            ),
        }

    def _assert_non_empty_flow(self, snapshot: dict[str, list[dict]]) -> None:
        self.assertGreater(len(snapshot["containers"]), 0)
        self.assertGreater(len(snapshot["deep_sea_vessels"]), 0)
        self.assertGreater(len(snapshot["feeders"]), 0)
        self.assertGreater(len(snapshot["barges"]), 0)
        self.assertGreater(len(snapshot["trains"]), 0)
        self.assertGreater(len(snapshot["trucks"]), 0)
        self.assertGreater(len(snapshot["truck_delivery_info"]), 0)
        self.assertGreater(len(snapshot["truck_pickup_info"]), 0)
        self.assertTrue(
            any(
                container["destination"] is not None
                for container in snapshot["containers"]
            ),
            "Expected at least one container to have a destination assigned.",
        )

    def test_reproducible_across_two_databases_with_fixed_seeds(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "run_1.sqlite", assume_tas=True, overwrite=True
                )
                manager_1 = self._configure_scenario()
                self._fix_all_seeds(42)
                manager_1.generate()
                snapshot_1 = self._take_generated_data_snapshot()

                database_chooser.create_new_sqlite_database(
                    "run_2.sqlite", assume_tas=True, overwrite=True
                )
                manager_2 = self._configure_scenario()
                self._fix_all_seeds(42)
                manager_2.generate()
                snapshot_2 = self._take_generated_data_snapshot()
            finally:
                database_chooser.close_current_connection()

        self._assert_non_empty_flow(snapshot_1)
        self.assertEqual(snapshot_1, snapshot_2)

    def test_reproducible_regeneration_in_same_database_and_same_manager(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "same_db.sqlite", assume_tas=True, overwrite=True
                )
                manager = self._configure_scenario()
                self._fix_all_seeds(123)

                manager.generate()
                snapshot_first = self._take_generated_data_snapshot()

                manager.generate()
                snapshot_second = self._take_generated_data_snapshot()

                database_chooser.load_existing_sqlite_database("same_db.sqlite")
                reloaded_manager = conflowgen.ContainerFlowGenerationManager()
                reloaded_manager.generate()
                snapshot_reloaded = self._take_generated_data_snapshot()
            finally:
                database_chooser.close_current_connection()

        self._assert_non_empty_flow(snapshot_first)
        self.assertEqual(snapshot_first, snapshot_second)
        self.assertEqual(snapshot_first, snapshot_reloaded)

    def test_reproducible_regardless_of_distribution_insertion_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "order_1.sqlite", assume_tas=True, overwrite=True
                )
                manager_1 = self._configure_scenario(
                    reverse_distribution_insertion_order=False
                )
                self._fix_all_seeds(7)
                manager_1.generate()
                snapshot_1 = self._take_generated_data_snapshot()

                database_chooser.create_new_sqlite_database(
                    "order_2.sqlite", assume_tas=True, overwrite=True
                )
                manager_2 = self._configure_scenario(
                    reverse_distribution_insertion_order=True
                )
                self._fix_all_seeds(7)
                manager_2.generate()
                snapshot_2 = self._take_generated_data_snapshot()
            finally:
                database_chooser.close_current_connection()

        self._assert_non_empty_flow(snapshot_1)
        self.assertEqual(snapshot_1, snapshot_2)

    def test_different_fixed_seeds_produce_different_results(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "seed_42.sqlite", assume_tas=True, overwrite=True
                )
                manager_1 = self._configure_scenario()
                self._fix_all_seeds(42)
                manager_1.generate()
                snapshot_1 = self._take_generated_data_snapshot()

                database_chooser.create_new_sqlite_database(
                    "seed_99.sqlite", assume_tas=True, overwrite=True
                )
                manager_2 = self._configure_scenario()
                self._fix_all_seeds(99)
                manager_2.generate()
                snapshot_2 = self._take_generated_data_snapshot()
            finally:
                database_chooser.close_current_connection()

        self._assert_non_empty_flow(snapshot_1)
        self._assert_non_empty_flow(snapshot_2)
        self.assertNotEqual(snapshot_1["containers"], snapshot_2["containers"])

    def test_distribution_approximator_reproducible_after_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "approx.sqlite", assume_tas=True, overwrite=True
                )
                repository = RandomSeedStoreRepository()
                repository.fix_random_seed("DistributionApproximator__", 11)
                repository.fix_random_seed("DistributionApproximator__class", 11)

                distribution = {
                    ContainerLength.twenty_feet: 1 / 3,
                    ContainerLength.forty_feet: 1 / 3,
                    ContainerLength.forty_five_feet: 1 / 3,
                }

                DistributionApproximator.reset_class_level_random()
                first_run = []
                for _ in range(5):
                    approximator = DistributionApproximator.from_distribution(
                        distribution, 10
                    )
                    first_run.append([approximator.sample() for _ in range(10)])

                DistributionApproximator.reset_class_level_random()
                second_run = []
                for _ in range(5):
                    approximator = DistributionApproximator.from_distribution(
                        distribution, 10
                    )
                    second_run.append([approximator.sample() for _ in range(10)])
            finally:
                database_chooser.close_current_connection()

        self.assertEqual(first_run, second_run)

    def test_reload_random_order_seed_for_postgresql(self) -> None:
        postgres_db = peewee.PostgresqlDatabase("scenario_db")
        database_proxy.initialize(postgres_db)
        try:
            with unittest.mock.patch(
                "conflowgen.database_connection.random_order.get_initialised_random_object"
            ) as mock_get_rng:
                mock_rng = MagicMock()
                mock_rng.getrandbits.return_value = 987654321
                mock_get_rng.return_value = mock_rng

                reload_random_order_seed(postgres_db)

                mock_get_rng.assert_called_once_with(POSTGRES_RANDOM_ORDER_SEED_NAME)
                self.assertEqual(
                    getattr(postgres_db, RANDOM_ORDER_SEED_ATTR), 987654321
                )
        finally:
            database_proxy.initialize(None)

    def test_clear_previous_container_flow_resets_postgresql_sequences(self) -> None:
        postgres_db = MagicMock(spec=peewee.PostgresqlDatabase)
        database_proxy.initialize(postgres_db)
        try:
            with (
                unittest.mock.patch.object(Container, "delete") as mock_c_del,
                unittest.mock.patch.object(
                    LargeScheduledVehicle, "delete"
                ) as mock_lsv_del,
                unittest.mock.patch.object(Truck, "delete") as mock_t_del,
                unittest.mock.patch.object(
                    TruckArrivalInformationForDelivery, "delete"
                ) as mock_deliv_del,
                unittest.mock.patch.object(
                    TruckArrivalInformationForPickup, "delete"
                ) as mock_pickup_del,
            ):
                ContainerFlowGenerationService.clear_previous_container_flow()

            mock_c_del.return_value.execute.assert_called_once()
            mock_lsv_del.return_value.execute.assert_called_once()
            mock_t_del.return_value.execute.assert_called_once()
            mock_deliv_del.return_value.execute.assert_called_once()
            mock_pickup_del.return_value.execute.assert_called_once()

            sql_calls = [
                call.args for call in postgres_db.execute_sql.call_args_list
            ]
            self.assertEqual(len(sql_calls), 9)
            for sql, params in sql_calls:
                self.assertEqual(
                    sql,
                    "SELECT setval(pg_get_serial_sequence(%s, 'id'), 1, false)",
                )
                self.assertEqual(len(params), 1)
        finally:
            database_proxy.initialize(None)

    def test_all_fixed_seeds_remain_fixed_after_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            database_chooser = conflowgen.DatabaseChooser(
                sqlite_databases_directory=tmpdir
            )
            try:
                database_chooser.create_new_sqlite_database(
                    "check_seeds.sqlite", assume_tas=True, overwrite=True
                )
                manager = self._configure_scenario()
                self._fix_all_seeds(77)
                manager.generate()

                stored_seeds = {
                    row.name: (row.is_random, row.random_seed)
                    for row in RandomSeedStore.select()
                }
            finally:
                database_chooser.close_current_connection()

        for seed_name in ALL_SQLITE_SEED_NAMES:
            self.assertIn(seed_name, stored_seeds)
            self.assertEqual(stored_seeds[seed_name], (False, 77))
