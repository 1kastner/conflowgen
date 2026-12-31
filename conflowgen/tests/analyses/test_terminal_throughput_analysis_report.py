import datetime

from conflowgen.analyses.terminal_throughput_analysis_report import (
    TerminalThroughputAnalysisReport,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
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
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestTerminalThroughputAnalysisReport(UnitTestCaseWithMatplotlib):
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
        ContainerFlowGenerationProperties.create(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
        )
        self.report = TerminalThroughputAnalysisReport()

    def test_get_report_as_text_with_start_end_date(self):
        """The report should accept start_date and end_date kwargs (passed by AutoReporter)."""
        report = self.report.get_report_as_text(
            start_date=datetime.datetime(2021, 12, 1),
            end_date=datetime.datetime(2021, 12, 11),
        )
        self.assertIsNotNone(report)
        self.assertIn("quayside", report)

    def test_get_report_as_graph_with_start_end_date(self):
        """The graph report should accept start_date and end_date kwargs."""
        ax = self.report.get_report_as_graph(
            start_date=datetime.datetime(2021, 12, 1),
            end_date=datetime.datetime(2021, 12, 11),
        )
        self.assertIsNotNone(ax)

    def test_get_report_as_text_with_period(self):
        report = self.report.get_report_as_text(period="month")
        self.assertIn("quayside", report)
        self.assertIn("month", report)

    def test_get_report_as_text_with_unit_teu(self):
        report = self.report.get_report_as_text(unit="teu")
        self.assertIn("quayside", report)
        self.assertIn("teu", report)

    def test_get_report_as_text_with_invalid_unit(self):
        with self.assertRaises(ValueError):
            self.report.get_report_as_text(unit="invalid")

    def test_graph(self):
        ax = self.report.get_report_as_graph()
        self.assertIsNotNone(ax)

    def test_graph_with_figsize(self):
        """The graph report should accept a figsize kwarg."""
        ax = self.report.get_report_as_graph(figsize=(12, 8))
        self.assertIsNotNone(ax)

    def test_graph_with_figsize_and_ax(self):
        """figsize should be ignored when ax is provided."""
        import matplotlib.pyplot as plt

        _fig, ax = plt.subplots()
        result = self.report.get_report_as_graph(ax=ax, figsize=(12, 8))
        self.assertIs(result, ax)
