import datetime
from unittest import mock

from conflowgen import ContainerLength, ModeOfTransport
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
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
from conflowgen.previews.rail_gate_throughput_preview import (
    RailGateThroughputPreview,
    TeuPerDay,
)
from conflowgen.previews.rail_gate_throughput_preview_report import (
    RailGateThroughputPreviewReport,
)
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestRailGateThroughputPreview(UnitTestCaseWithMatplotlib):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                ModeOfTransportDistribution,
                ContainerLengthDistribution,
                ContainerFlowGenerationProperties,
            ]
        )
        now = datetime.datetime.now()
        ModeOfTransportDistributionRepository().set_mode_of_transport_distributions(
            {
                ModeOfTransport.truck: {
                    ModeOfTransport.truck: 0.1,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.4,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.train: {
                    ModeOfTransport.truck: 0,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.5,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.barge: {
                    ModeOfTransport.truck: 0,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.5,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.feeder: {
                    ModeOfTransport.truck: 0.2,
                    ModeOfTransport.train: 0.4,
                    ModeOfTransport.barge: 0.1,
                    ModeOfTransport.feeder: 0.15,
                    ModeOfTransport.deep_sea_vessel: 0.15,
                },
                ModeOfTransport.deep_sea_vessel: {
                    ModeOfTransport.truck: 0.2,
                    ModeOfTransport.train: 0.4,
                    ModeOfTransport.barge: 0.1,
                    ModeOfTransport.feeder: 0.15,
                    ModeOfTransport.deep_sea_vessel: 0.15,
                },
            }
        )
        ContainerLengthDistributionRepository().set_distribution(
            {
                ContainerLength.twenty_feet: 1,
                ContainerLength.forty_feet: 0,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=now, end_date=now + datetime.timedelta(weeks=2)
        )  # mostly use default values
        self.preview = RailGateThroughputPreview(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
            transportation_buffer=0.0,
        )

    def test_get_daily_teu(self):
        two_days_later = datetime.datetime.now() + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        daily_teu = self.preview.get_daily_teu()
        # The single train brings 100 TEU and, as flows are balanced, takes 100 TEU away within 14 days
        self.assertAlmostEqual(daily_teu.inbound, 100 / 14)
        self.assertAlmostEqual(daily_teu.outbound, 100 / 14)

    def test_get_daily_teu_over_time(self):
        now = datetime.datetime.now()
        two_days_later = now + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        daily_teu_over_time = self.preview.get_daily_teu_over_time()
        # The single train arrives two days later with 100 TEU inbound and outbound
        arrival_date = two_days_later.date()
        self.assertIn(arrival_date, daily_teu_over_time)
        self.assertAlmostEqual(daily_teu_over_time[arrival_date].inbound, 100)
        self.assertAlmostEqual(daily_teu_over_time[arrival_date].outbound, 100)
        # All other days should have 0 TEU
        for date, teu in daily_teu_over_time.items():
            if date != arrival_date:
                self.assertAlmostEqual(teu.inbound, 0)
                self.assertAlmostEqual(teu.outbound, 0)

    def test_report_as_text(self):
        report = RailGateThroughputPreviewReport().get_report_as_text()
        self.assertIn("average inbound rail gate throughput", report)
        self.assertIn("average outbound rail gate throughput", report)
        self.assertIn("average total rail gate throughput", report)

    def test_report_as_text_direction_inbound(self):
        report = RailGateThroughputPreviewReport().get_report_as_text(direction="inbound")
        self.assertIn("average inbound rail gate throughput", report)
        self.assertNotIn("average outbound rail gate throughput", report)
        self.assertNotIn("average total rail gate throughput", report)

    def test_report_as_text_direction_outbound(self):
        report = RailGateThroughputPreviewReport().get_report_as_text(direction="outbound")
        self.assertNotIn("average inbound rail gate throughput", report)
        self.assertIn("average outbound rail gate throughput", report)
        self.assertNotIn("average total rail gate throughput", report)

    def test_report_as_text_invalid_direction(self):
        with self.assertRaises(AssertionError):
            RailGateThroughputPreviewReport().get_report_as_text(direction="invalid")

    def test_report_as_graph_no_data(self):
        report = RailGateThroughputPreviewReport()
        ax = report.get_report_as_graph(figsize=(8, 4))
        self.assertEqual(len(ax.lines), 0)
        self.assertTrue(any(text.get_text() == "No data" for text in ax.texts))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))
        self.assertIs(ax, report.get_report_as_graph(ax=ax, figsize=(12, 6)))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))

    def test_report_as_graph_direction_both(self):
        now = datetime.datetime.now()
        arrival_date = (now + datetime.timedelta(days=2)).date()
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=arrival_date,
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        report = RailGateThroughputPreviewReport()
        ax = report.get_report_as_graph(direction="both")
        self.assertEqual(len(ax.lines), 2)
        self.assertEqual("Estimated", ax.lines[0].get_label())
        self.assertAlmostEqual(ax.lines[1].get_ydata()[0], 200 / 15, places=5)
        self.assertEqual("Average (13.3 TEU)", ax.lines[1].get_label())
        report_text = report.get_report_as_text()
        self.assertIn("14.3", report_text)
        self.assertIn("13.3", report_text)
        self.assertEqual("Expected rail gate throughput", ax.get_title())

    def test_report_as_graph_direction_inbound(self):
        now = datetime.datetime.now()
        arrival_date = (now + datetime.timedelta(days=2)).date()
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=arrival_date,
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        report = RailGateThroughputPreviewReport()
        ax = report.get_report_as_graph(direction="inbound")
        # Should have 2 lines: the inbound daily series + the average horizontal line
        self.assertEqual(len(ax.lines), 2)
        self.assertIn("(inbound)", ax.get_title())
        self.assertAlmostEqual(100 / 15, ax.lines[1].get_ydata()[0])

    def test_report_as_graph_direction_outbound(self):
        now = datetime.datetime.now()
        arrival_date = (now + datetime.timedelta(days=2)).date()
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=arrival_date,
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        report = RailGateThroughputPreviewReport()
        ax = report.get_report_as_graph(direction="outbound")
        # Should have 2 lines: the outbound daily series + the average horizontal line
        self.assertEqual(len(ax.lines), 2)
        self.assertIn("(outbound)", ax.get_title())
        self.assertAlmostEqual(100 / 15, ax.lines[1].get_ydata()[0])

    def test_report_as_graph_invalid_direction(self):
        report = RailGateThroughputPreviewReport()
        with self.assertRaises(AssertionError):
            report.get_report_as_graph(direction="invalid")

    def test_graph_uses_selected_direction_for_series_and_average(self):
        report = RailGateThroughputPreviewReport()
        daily_teu = {
            datetime.date(2025, 1, 1): TeuPerDay(inbound=6, outbound=2),
            datetime.date(2025, 1, 2): TeuPerDay(inbound=0, outbound=8),
        }
        with mock.patch.object(report.preview, "get_daily_teu_over_time", return_value=daily_teu):
            for direction, values, average in (
                ("both", [8, 8], 8),
                ("inbound", [6, 0], 3),
                ("outbound", [2, 8], 5),
            ):
                with self.subTest(direction=direction):
                    ax = report.get_report_as_graph(direction=direction)
                    self.assertEqual(values, list(ax.lines[0].get_ydata()))
                    self.assertEqual(average, ax.lines[1].get_ydata()[0])
                    self.assertIn(f"{average:.1f}", report.get_report_as_text(direction=direction))
