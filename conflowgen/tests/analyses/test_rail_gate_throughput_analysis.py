import datetime
import unittest

from conflowgen.analyses.rail_gate_throughput_analysis import RailGateThroughputAnalysis
from conflowgen.analyses.rail_gate_throughput_analysis_report import (
    RailGateThroughputAnalysisReport,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import LargeScheduledVehicle, Train, Truck
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestRailGateThroughputAnalysis(unittest.TestCase):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables([Schedule, Container, LargeScheduledVehicle, Train, Truck, Destination])
        self.sqlite_db.create_tables([ContainerFlowGenerationProperties])
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2021, 12, 1), end_date=datetime.datetime(2021, 12, 6)
        )
        self.analysis = RailGateThroughputAnalysis()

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

    @staticmethod
    def _create_container(length, **kwargs) -> None:
        Container.create(
            weight=20,
            length=length,
            storage_requirement=StorageRequirement.standard,
            **kwargs,
        )

    def test_with_no_data(self):
        self.assertEqual({}, self.analysis.get_throughput_over_time())

    def test_teu_per_24_hours_inbound_and_outbound(self):
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )
        self._create_container(
            ContainerLength.twenty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.feeder,
            picked_up_by_initial=ModeOfTransport.feeder,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        both = self.analysis.get_throughput_over_time()
        # With padding: Nov 30 (0) + Dec 1 (3) + Dec 2 (0) + Dec 3 (2) + Dec 4 (0)
        self.assertEqual(
            {
                datetime.datetime(2021, 11, 30): 0,
                datetime.datetime(2021, 12, 1): 3,
                datetime.datetime(2021, 12, 2): 0,
                datetime.datetime(2021, 12, 3): 2,
                datetime.datetime(2021, 12, 4): 0,
            },
            both,
        )
        # Inbound only: padding + Dec 1 (3 TEU) + padding
        self.assertEqual(
            {
                datetime.datetime(2021, 11, 30): 0,
                datetime.datetime(2021, 12, 1): 3,
                datetime.datetime(2021, 12, 2): 0,
            },
            self.analysis.get_throughput_over_time(outbound=False),
        )
        # Outbound only: padding + Dec 3 (2 TEU) + padding
        self.assertEqual(
            {
                datetime.datetime(2021, 12, 2): 0,
                datetime.datetime(2021, 12, 3): 2,
                datetime.datetime(2021, 12, 4): 0,
            },
            self.analysis.get_throughput_over_time(inbound=False),
        )
        report = RailGateThroughputAnalysisReport()
        ax = report.get_report_as_graph(figsize=(10, 5))
        self.assertEqual([0, 3, 0, 2, 0], list(ax.lines[0].get_ydata()))
        self.assertEqual("Actual", ax.lines[0].get_label())
        self.assertEqual(1, ax.lines[1].get_ydata()[0])
        self.assertEqual("Average (1.0 TEU)", ax.lines[1].get_label())
        self.assertIn("1.0", report.get_report_as_text())
        self.assertEqual((10, 5), tuple(ax.figure.get_size_inches()))

        inbound_ax = report.get_report_as_graph(outbound=False)
        self.assertEqual("Analysis of rail gate throughput (inbound)", inbound_ax.get_title())
        self.assertEqual(1, inbound_ax.lines[1].get_ydata()[0])

    def test_report_as_text(self):
        report = RailGateThroughputAnalysisReport().get_report_as_text()
        self.assertIn("maximum daily rail gate throughput", report)

    def test_report_graph_no_data_with_figsize_and_existing_axes(self):
        report = RailGateThroughputAnalysisReport()
        ax = report.get_report_as_graph(figsize=(8, 4))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))
        self.assertEqual(0, len(ax.lines))
        self.assertTrue(any(text.get_text() == "No data" for text in ax.texts))
        self.assertIs(ax, report.get_report_as_graph(ax=ax, figsize=(12, 6)))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))

    def test_with_period_week(self):
        """Test aggregation by week instead of day"""
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        result = self.analysis.get_throughput_over_time(period="week")
        # With padding: 1 week before + 1 week of data + 1 week after = 3 weeks
        # One 40ft container (2 TEU) delivered by train + picked up by train = 4 TEU total
        self.assertEqual(3, len(result))
        self.assertEqual([0, 4, 0], list(result.values()))

    def test_with_period_month(self):
        """Test aggregation by month"""
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        result = self.analysis.get_throughput_over_time(period="month")
        # With padding: 1 month before + 1 month of data + 1 month after = 3 months
        # One 40ft container (2 TEU) delivered by train + picked up by train = 4 TEU total
        self.assertEqual(3, len(result))
        self.assertEqual([0, 4, 0], list(result.values()))

    def test_with_invalid_period(self):
        """Test that invalid period raises ValueError"""
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(period="year")
