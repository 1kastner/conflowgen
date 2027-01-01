import datetime
import unittest

from conflowgen.analyses.quay_side_throughput_analysis import QuaySideThroughputAnalysis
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


class TestQuaySideThroughputAnalysis(unittest.TestCase):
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
        self.analysis = QuaySideThroughputAnalysis()

    def test_with_no_data(self):
        """If no schedules are provided, no capacity is needed"""
        no_action_at_quay_side = self.analysis.get_throughput_over_time()
        self.assertEqual(no_action_at_quay_side, {})

    def test_date_bounds_apply_to_each_quay_crossing(self):
        crossing = datetime.datetime(2025, 1, 11, 12)
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=crossing.date(), vehicle_arrives_at_time=crossing.time(),
            average_vehicle_capacity=300, average_inbound_container_volume=100,
        )
        vehicles = [
            LargeScheduledVehicle.create(
                vehicle_name=name, capacity_in_teu=300, inbound_container_volume=100,
                scheduled_arrival=crossing + offset, schedule=schedule,
            )
            for name, offset in (
                ("before", -datetime.timedelta(hours=1)),
                ("at", datetime.timedelta(0)),
                ("after", datetime.timedelta(hours=1)),
            )
        ]
        pickup = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=crossing + datetime.timedelta(days=2)
        )
        delivery = TruckArrivalInformationForDelivery.create(
            realized_container_delivery_time=crossing - datetime.timedelta(days=2)
        )
        pickup_truck = Truck.create(
            delivers_container=False, picks_up_container=True,
            truck_arrival_information_for_pickup=pickup,
        )
        delivery_truck = Truck.create(
            delivers_container=True, picks_up_container=False,
            truck_arrival_information_for_delivery=delivery,
        )
        common = {
            "weight": 20, "length": ContainerLength.twenty_feet,
            "storage_requirement": StorageRequirement.standard,
        }
        Container.create(
            **common, delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=vehicles[1],
            picked_up_by=ModeOfTransport.truck, picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=pickup_truck,
        )
        Container.create(
            **common, delivered_by=ModeOfTransport.truck, delivered_by_truck=delivery_truck,
            picked_up_by=ModeOfTransport.feeder, picked_up_by_initial=ModeOfTransport.feeder,
            picked_up_by_large_scheduled_vehicle=vehicles[1],
        )
        for inbound, outbound in ((0, 1), (1, 2), (1, 1)):
            Container.create(
                **common, delivered_by=ModeOfTransport.feeder,
                delivered_by_large_scheduled_vehicle=vehicles[inbound],
                picked_up_by=ModeOfTransport.feeder, picked_up_by_initial=ModeOfTransport.feeder,
                picked_up_by_large_scheduled_vehicle=vehicles[outbound],
            )

        for inbound, outbound, expected in ((True, True, 6), (True, False, 3), (False, True, 3)):
            with self.subTest(inbound=inbound, outbound=outbound):
                result = self.analysis.get_throughput_over_time(
                    inbound=inbound, outbound=outbound, start_date=crossing, end_date=crossing, period="hour",
                )
                self.assertEqual(result[crossing], expected)
                self.assertEqual(sum(result.values()), expected)
        no_crossing = crossing - datetime.timedelta(hours=2)
        self.assertEqual(self.analysis.get_throughput_over_time(
            start_date=no_crossing, end_date=no_crossing, period="hour"
        ), {})
        self.assertEqual(sum(self.analysis.get_throughput_over_time(period="hour").values()), 8)
        self.assertEqual(sum(self.analysis.get_throughput_over_time(
            start_date=crossing, period="hour"
        ).values()), 7)
        self.assertEqual(sum(self.analysis.get_throughput_over_time(
            end_date=crossing, period="hour"
        ).values()), 7)
        self.assertEqual(sum(self.analysis.get_throughput_over_time(
            start_date=crossing + datetime.timedelta(microseconds=1), period="hour"
        ).values()), 1)
        self.assertEqual(sum(self.analysis.get_throughput_over_time(
            end_date=crossing - datetime.timedelta(microseconds=1), period="hour"
        ).values()), 1)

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

        used_quay_side_capacity_over_time = self.analysis.get_throughput_over_time()
        self.assertEqual(len(used_quay_side_capacity_over_time), 3)
        self.assertSetEqual(set(used_quay_side_capacity_over_time.values()), {0, 1})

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

        used_quay_side_capacity_over_time = self.analysis.get_throughput_over_time()
        self.assertEqual(len(used_quay_side_capacity_over_time), 3)
        self.assertSetEqual(set(used_quay_side_capacity_over_time.values()), {0, 2})

    def test_with_period_day(self):
        """Test aggregation by day instead of week"""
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

    def test_with_period_month(self):
        """Test aggregation by month"""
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

        result = self.analysis.get_throughput_over_time(period="month")
        # With padding: 1 month before + 1 month of data + 1 month after = 3 months
        self.assertEqual(3, len(result))
        self.assertSetEqual({0, 1}, set(result.values()))

    def test_with_invalid_period(self):
        """Test that invalid period raises ValueError"""
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(period="year")
