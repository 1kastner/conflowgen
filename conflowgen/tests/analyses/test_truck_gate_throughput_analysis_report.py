import datetime
from unittest import mock

from conflowgen.analyses.truck_gate_throughput_analysis_report import (
    TruckGateThroughputAnalysisReport,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.models.random_seed_store import RandomSeedStore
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
from conflowgen.domain_models.vehicle import Feeder, LargeScheduledVehicle, Train, Truck
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


def setup_feeder_data():
    """When a feeder arrives, throughput at the quay side rises"""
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


class TestTruckGateThroughputAnalysisReport(UnitTestCaseWithMatplotlib):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                Container,
                LargeScheduledVehicle,
                Truck,
                TruckArrivalInformationForPickup,
                TruckArrivalInformationForDelivery,
                Feeder,
                ModeOfTransportDistribution,
                Destination,
                ContainerFlowGenerationProperties,
                Train,
                RandomSeedStore,
            ]
        )
        mode_of_transport_distribution_seeder.seed()
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2021, 12, 1),
            end_date=datetime.datetime(2021, 12, 6),
        )
        self.analysis = TruckGateThroughputAnalysisReport()

    def test_with_no_data(self):
        """If no schedules are provided, no throughput is generated"""
        actual_report = self.analysis.get_report_as_text()
        expected_report = """
                                     (reported in boxes)
maximum hourly truck gate throughput:                  0
average hourly truck gate throughput:                0.0
standard deviation:                                 -1.0
(rounding errors might exist)
"""
        self.assertEqual(actual_report, expected_report)

    def test_with_two_trucks(self):
        setup_feeder_data()
        actual_report = self.analysis.get_report_as_text()
        expected_report = """
                                     (reported in boxes)
maximum hourly truck gate throughput:                  1
average hourly truck gate throughput:                0.1
standard deviation:                                  0.3
(rounding errors might exist)
"""
        self.assertEqual(actual_report, expected_report)

    def test_with_train(self):
        """The train is ignored during reporting"""
        now = datetime.datetime.now()
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=now.date(),
            vehicle_arrives_at_time=now.time(),
            average_vehicle_capacity=90,
            average_inbound_container_volume=90,
        )
        train_lsv = LargeScheduledVehicle.create(
            vehicle_name="TestTrain1",
            capacity_in_teu=90,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=now,
            schedule=schedule,
        )
        Train.create(large_scheduled_vehicle=train_lsv)
        aip = TruckArrivalInformationForPickup.create(
            realized_container_pickup_time=datetime.datetime.now()
            + datetime.timedelta(hours=25)
        )
        Truck.create(
            delivers_container=False,
            picks_up_container=True,
            truck_arrival_information_for_delivery=None,
            truck_arrival_information_for_pickup=aip,
        )
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=train_lsv,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.truck,
            picked_up_by_large_scheduled_vehicle=train_lsv,
        )
        actual_report = self.analysis.get_report_as_text()
        expected_report = """
                                     (reported in boxes)
maximum hourly truck gate throughput:                  0
average hourly truck gate throughput:                0.0
standard deviation:                                 -1.0
(rounding errors might exist)
"""
        self.assertEqual(actual_report, expected_report)

    def test_graph_with_no_data(self):
        empty_graph = self.analysis.get_report_as_graph()
        self.assertIsNotNone(empty_graph)
        self.assertTrue(any(text.get_text() == "No data" for text in empty_graph.texts))
        self.assertIs(empty_graph, self.analysis.get_report_as_graph(ax=empty_graph))

    def test_graph_with_two_trucks(self):
        setup_feeder_data()
        graph = self.analysis.get_report_as_graph()
        self.assertEqual("Actual", graph.lines[0].get_label())
        self.assertAlmostEqual(
            sum(graph.lines[0].get_ydata()) / len(graph.lines[0].get_ydata()),
            graph.lines[1].get_ydata()[0],
        )

    def test_graph_outbound_filter_and_figsize(self):
        throughput = {
            datetime.datetime(2025, 1, 1): 0,
            datetime.datetime(2025, 1, 1, 1): 4,
            datetime.datetime(2025, 1, 1, 2): 0,
        }
        with mock.patch.object(
            self.analysis.analysis, "get_throughput_over_time", return_value=throughput
        ) as get_throughput:
            graph = self.analysis.get_report_as_graph(inbound=False, outbound=True, figsize=(8, 4))

        get_throughput.assert_called_once_with(
            inbound=False, outbound=True, start_date=None, end_date=None, period="hour"
        )
        self.assertEqual((8, 4), tuple(graph.figure.get_size_inches()))
        self.assertEqual("Analysis of truck gate throughput (outbound)", graph.get_title())
        self.assertEqual([0, 4, 0], list(graph.lines[0].get_ydata()))
        self.assertAlmostEqual(4 / 3, graph.lines[1].get_ydata()[0])
        self.assertEqual("Number of boxes (hourly count)", graph.get_ylabel())
