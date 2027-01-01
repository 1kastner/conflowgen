import datetime
import unittest
from types import SimpleNamespace

from conflowgen.analyses.truck_gate_throughput_analysis import (
    TruckGateThroughputAnalysis,
)
from conflowgen.comparisons.truck_gate_throughput_comparison import (
    TruckGateThroughputComparison,
)
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
    TruckArrivalInformationForPickup,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_seeders import (
    mode_of_transport_distribution_seeder,
)
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import Feeder, LargeScheduledVehicle, Truck
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestTruckGateThroughputAnalysis(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                Container,
                LargeScheduledVehicle,
                Truck,
                TruckArrivalInformationForDelivery,
                TruckArrivalInformationForPickup,
                Feeder,
                ModeOfTransportDistribution,
                Destination,
            ]
        )
        mode_of_transport_distribution_seeder.seed()
        self.analysis = TruckGateThroughputAnalysis()

    def test_with_no_data(self):
        """If no schedules are provided, no capacity is needed"""
        no_action_at_truck_gate = self.analysis.get_throughput_over_time()
        self.assertEqual(no_action_at_truck_gate, {})

    def test_comparison_counts_actual_events_outside_selected_range(self):
        middle = datetime.datetime(2025, 1, 6, 12)
        for offset in range(-2, 3):
            arrival = middle + datetime.timedelta(hours=offset, minutes=15)
            Container.create(
                weight=20,
                length=ContainerLength.twenty_feet,
                storage_requirement=StorageRequirement.standard,
                delivered_by=ModeOfTransport.truck,
                picked_up_by=ModeOfTransport.feeder,
                picked_up_by_initial=ModeOfTransport.feeder,
                cached_arrival_time=arrival,
                cached_departure_time=arrival + datetime.timedelta(days=1),
            )
        preview = SimpleNamespace(
            start_date=middle.date(),
            end_date=middle.date() + datetime.timedelta(days=1),
            get_truck_arrivals_over_time=lambda inbound, outbound, **kwargs: {middle: 2},
        )
        comparison = TruckGateThroughputComparison(
            preview, start_date=middle, end_date=middle + datetime.timedelta(minutes=59),
            inbound=True, outbound=False,
        ).get_comparison()

        self.assertEqual(comparison.index[0], middle - datetime.timedelta(hours=2))
        self.assertEqual(comparison.index[-1], middle + datetime.timedelta(hours=2))
        self.assertEqual(list(comparison.analysis), [1, 1, 1, 1, 1])

    def test_with_single_container(self):
        now = datetime.datetime.now()
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        feeder_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=25)
        )
        truck = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        truck_gate_throughput = self.analysis.get_throughput_over_time()
        self.assertEqual(3, len(truck_gate_throughput))
        self.assertSetEqual({0, 1}, set(truck_gate_throughput.values()))

    def test_with_two_containers(self):
        now = datetime.datetime.now()
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        feeder_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=25)
        )
        truck = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )
        aip_2 = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=12)
        )
        truck_2 = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip_2,
        )
        Container.create(
            weight=20,
            length=ContainerLength.forty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck_2,
        )

        truck_gate_throughput = self.analysis.get_throughput_over_time()
        self.assertEqual(16, len(truck_gate_throughput))
        self.assertSetEqual({0, 1}, set(truck_gate_throughput.values()))

    def test_with_two_containers_and_end_time(self):
        now = datetime.datetime.now()
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        feeder_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=25)
        )
        truck = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )
        aip_2 = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=12)
        )
        truck_2 = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip_2,
        )
        Container.create(
            weight=20,
            length=ContainerLength.forty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck_2,
        )

        truck_gate_throughput = self.analysis.get_throughput_over_time(
            start_date=now, end_date=now + datetime.timedelta(hours=14)
        )
        self.assertEqual(17, len(truck_gate_throughput))
        self.assertSetEqual({0, 1}, set(truck_gate_throughput.values()))

    def test_with_period_day(self):
        """Test aggregation by day instead of hour"""
        now = datetime.datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        feeder_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=now + datetime.timedelta(hours=2)
        )
        truck = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        result = self.analysis.get_throughput_over_time(period="day")
        # With padding: 1 day before + 1 day of data + 1 day after = 3 days
        self.assertEqual(3, len(result))
        self.assertSetEqual({0, 1}, set(result.values()))

    def test_with_period_week(self):
        """Test aggregation by week"""
        now = datetime.datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        feeder_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=now + datetime.timedelta(hours=2)
        )
        truck = Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder_lsv,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        result = self.analysis.get_throughput_over_time(period="week")
        # With padding: 1 week before + 1 week of data + 1 week after = 3 weeks
        self.assertEqual(3, len(result))
        self.assertSetEqual({0, 1}, set(result.values()))

    def test_with_invalid_period(self):
        """Test that invalid period raises ValueError"""
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(period="year")
