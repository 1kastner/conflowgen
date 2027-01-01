import datetime
import unittest

from conflowgen.analyses.terminal_throughput_analysis import (
    TerminalThroughputAnalysis,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    DirectionalThroughput,
    TerminalThroughputAnalysisResult,
    YardThroughputByFlowDirection,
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
from conflowgen.domain_models.vehicle import (
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestTerminalThroughputAnalysis(unittest.TestCase):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                Container,
                LargeScheduledVehicle,
                Truck,
                Train,
                Feeder,
                TruckArrivalInformationForDelivery,
                TruckArrivalInformationForPickup,
                ModeOfTransportDistribution,
                Destination,
                ContainerFlowGenerationProperties,
            ]
        )
        mode_of_transport_distribution_seeder.seed()
        # Set scenario: 10 days
        ContainerFlowGenerationProperties.create(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 10),
        )
        self.analysis = TerminalThroughputAnalysis()

    def _create_feeder(self, arrival: datetime.datetime) -> LargeScheduledVehicle:
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name=f"TestFeederService{arrival.isoformat()}",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        lsv = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder",
            capacity_in_teu=300,
            inbound_container_volume=300,
            scheduled_arrival=arrival,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=lsv)
        return lsv

    def _create_train(self, arrival: datetime.datetime) -> LargeScheduledVehicle:
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name=f"TestTrainService{arrival.isoformat()}",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=90,
            average_inbound_container_volume=90,
        )
        lsv = LargeScheduledVehicle.create(
            vehicle_name="TestTrain",
            capacity_in_teu=90,
            inbound_container_volume=90,
            scheduled_arrival=arrival,
            schedule=schedule,
        )
        Train.create(large_scheduled_vehicle=lsv)
        return lsv

    def _create_truck(self, pickup_time: datetime.datetime) -> Truck:
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=pickup_time
        )
        return Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )

    def test_with_no_data(self):
        result = self.analysis.get_throughput_comparison()
        self.assertEqual(0.0, result.quayside.inbound.containers)
        self.assertEqual(0.0, result.quayside.inbound.teu)
        self.assertEqual(0.0, result.yard.import_flow.containers)
        self.assertEqual(0.0, result.yard.import_flow.teu)
        self.assertEqual(0.0, result.truck_gate.inbound.containers)
        self.assertEqual(0.0, result.truck_gate.inbound.teu)
        self.assertEqual(0.0, result.rail_gate.inbound.containers)
        self.assertEqual(0.0, result.rail_gate.inbound.teu)

    def test_with_single_container_feeder_to_truck(self):
        """One container: feeder (quayside) inbound, truck outbound"""
        now = datetime.datetime(2021, 12, 5, 10, 0)
        feeder = self._create_feeder(now)
        truck = self._create_truck(now + datetime.timedelta(hours=5))

        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,  # 1 TEU
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        # Scenario: 10 days
        # Quayside: 1 container inbound (feeder) = 1 movement, 1 TEU
        # Yard: 1 container, 1 TEU
        # Truck gate: 1 container outbound (truck) = 1 movement, 1 TEU
        # Rail gate: 0

        result = self.analysis.get_throughput_comparison(period="day")
        # Daily: divide by 10 days
        self.assertAlmostEqual(0.1, result.quayside.inbound.containers, places=5)  # 1/10
        self.assertAlmostEqual(0.1, result.quayside.inbound.teu, places=5)
        self.assertAlmostEqual(0.1, result.yard.import_flow.containers, places=5)  # 1/10
        self.assertAlmostEqual(0.1, result.yard.import_flow.teu, places=5)
        self.assertEqual(0.0, result.truck_gate.inbound.containers)
        self.assertEqual(0.0, result.truck_gate.inbound.teu)
        self.assertAlmostEqual(0.1, result.truck_gate.outbound.containers, places=5)
        self.assertAlmostEqual(0.1, result.truck_gate.outbound.teu, places=5)
        self.assertEqual(0.0, result.rail_gate.inbound.containers)
        self.assertEqual(0.0, result.rail_gate.inbound.teu)

    def test_with_period_week(self):
        """Test scaling to weekly"""
        now = datetime.datetime(2021, 12, 5, 10, 0)
        feeder = self._create_feeder(now)
        truck = self._create_truck(now + datetime.timedelta(hours=5))

        Container.create(
            weight=20,
            length=ContainerLength.forty_feet,  # 2 TEU
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        result = self.analysis.get_throughput_comparison(period="week")
        # Scenario: 10 days = 10/7 weeks
        # Quayside: 1 movement, 2 TEU → 2 / (10/7) = 1.4 TEU/week
        self.assertAlmostEqual(0.7, result.quayside.inbound.containers, places=5)  # 1 / (10/7)
        self.assertAlmostEqual(1.4, result.quayside.inbound.teu, places=5)  # 2 / (10/7)

    def test_with_train_container(self):
        """Container delivered by train"""
        now = datetime.datetime(2021, 12, 5, 10, 0)
        train = self._create_train(now)
        truck = self._create_truck(now + datetime.timedelta(hours=5))

        Container.create(
            weight=20,
            length=ContainerLength.forty_feet,  # 2 TEU
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=train,
            picked_up_by=ModeOfTransport.truck,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_truck=truck,
        )

        result = self.analysis.get_throughput_comparison(period="day")
        # Rail gate: 1 movement, 2 TEU → 0.2 per day (10 days)
        self.assertAlmostEqual(0.1, result.rail_gate.inbound.containers, places=5)
        self.assertAlmostEqual(0.2, result.rail_gate.inbound.teu, places=5)
        self.assertEqual(0.0, result.quayside.inbound.containers)

    def test_mixed_flows_and_date_boundaries(self):
        start = datetime.datetime(2021, 12, 5)
        end = start + datetime.timedelta(days=1)
        containers = [
            (ModeOfTransport.feeder, ModeOfTransport.truck, ContainerLength.twenty_feet, start, end),
            (ModeOfTransport.truck, ModeOfTransport.deep_sea_vessel, ContainerLength.forty_feet, start, end),
            (ModeOfTransport.feeder, ModeOfTransport.deep_sea_vessel, ContainerLength.forty_five_feet, start, end),
            (ModeOfTransport.barge, ModeOfTransport.train, ContainerLength.other, start, end),
            (ModeOfTransport.train, ModeOfTransport.feeder, ContainerLength.twenty_feet, start, end),
            (ModeOfTransport.deep_sea_vessel, ModeOfTransport.train, ContainerLength.forty_feet, start, end),
            (ModeOfTransport.truck, ModeOfTransport.barge, ContainerLength.twenty_feet, start, end),
            (ModeOfTransport.feeder, ModeOfTransport.truck, ContainerLength.forty_feet,
             start - datetime.timedelta(seconds=1), end),
            (ModeOfTransport.feeder, ModeOfTransport.truck, ContainerLength.forty_feet,
             start, end + datetime.timedelta(seconds=1)),
        ]
        for delivered_by, picked_up_by, length, arrival, departure in containers:
            Container.create(
                weight=20,
                length=length,
                storage_requirement=StorageRequirement.standard,
                delivered_by=delivered_by,
                picked_up_by=picked_up_by,
                picked_up_by_initial=picked_up_by,
                cached_arrival_time=arrival,
                cached_departure_time=departure,
            )

        result = self.analysis.get_throughput_comparison(start_date=start, end_date=end)

        self.assertEqual(
            TerminalThroughputAnalysisResult(
                quayside=DirectionalThroughput(AreaThroughput(3, 5.25), AreaThroughput(3, 5.25)),
                yard=YardThroughputByFlowDirection(
                    import_flow=AreaThroughput(2, 3),
                    export_flow=AreaThroughput(2, 3),
                    transshipment_flow=AreaThroughput(1, 2.25),
                    undefined=AreaThroughput(2, 3.5),
                ),
                truck_gate=DirectionalThroughput(AreaThroughput(2, 3), AreaThroughput(1, 1)),
                rail_gate=DirectionalThroughput(AreaThroughput(1, 1), AreaThroughput(2, 4.5)),
            ),
            result,
        )

    def test_with_invalid_period(self):
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_comparison(period="invalid")
