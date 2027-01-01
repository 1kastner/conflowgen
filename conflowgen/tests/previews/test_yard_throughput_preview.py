import datetime
from unittest import mock

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview
from conflowgen.previews.yard_throughput_preview_report import (
    YardThroughputPreviewReport,
)
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestYardThroughputPreview(UnitTestCaseWithMatplotlib):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        seed_all_distributions()
        # Use a fixed container length distribution: all 20-foot containers (1 TEU each)
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 1.0,
                ContainerLength.forty_feet: 0.0,
                ContainerLength.forty_five_feet: 0.0,
                ContainerLength.other: 0.0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2025, 1, 1),
            end_date=datetime.datetime(2025, 1, 15),
        )
        self.preview = YardThroughputPreview(
            start_date=datetime.date(2025, 1, 1),
            end_date=datetime.date(2025, 1, 15),
            transportation_buffer=0.0,
        )

    def test_with_no_schedules(self):
        result = self.preview.get_throughput_over_time()
        self.assertEqual({}, result)

    def test_hourly_period_is_not_supported(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(period="hour")
        with self.assertRaises(ValueError):
            self.preview.get_average_throughput(period="hour")

    def test_single_schedule_daily(self):
        # One feeder arrival on day 1 with 100 TEU (= 100 boxes with 20-foot containers)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,  # 48 hours = 2 days
        ):
            result = self.preview.get_throughput_over_time()

        # Inbound on day 1, outbound on day 3 (48h later)
        self.assertEqual(
            {
                datetime.datetime(2025, 1, 1): 100.0,  # inbound
                datetime.datetime(2025, 1, 2): 0.0,
                datetime.datetime(2025, 1, 3): 100.0,  # outbound
            },
            result,
        )

    def test_updated_preview_configuration_is_not_cached(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            initial_result = self.preview.get_throughput_over_time(direction="inbound")
            self.assertEqual({datetime.datetime(2025, 1, 1): 100.0}, initial_result)

            self.preview.update(
                start_date=datetime.date(2025, 1, 2),
                end_date=datetime.date(2025, 1, 15),
                transportation_buffer=0.5,
            )
            updated_result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual({}, updated_result)

    def test_single_schedule_inbound_only(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual({datetime.datetime(2025, 1, 1): 100.0}, result)

    def test_single_schedule_outbound_only(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(direction="outbound")

        self.assertEqual({datetime.datetime(2025, 1, 3): 100.0}, result)

    def test_weekly_period(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),  # Wednesday
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(period="week")

        # Both movements are in the same week (week starting Monday 2024-12-30)
        self.assertEqual({datetime.datetime(2024, 12, 30): 200.0}, result)

    def test_monthly_period(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(period="month")

        # Both movements are in January 2025
        self.assertEqual({datetime.datetime(2025, 1, 1): 200.0}, result)

    def test_multiple_schedules(self):
        # Feeder arrives day 1 with 100 TEU
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="FeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Train arrives day 2 with 50 TEU
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TrainService",
            vehicle_arrives_at=datetime.date(2025, 1, 2),
            vehicle_arrives_at_time=datetime.time(14, 0),
            average_vehicle_capacity=90,
            average_inbound_container_volume=50,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,  # 24 hours = 1 day
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual(
            {
                datetime.datetime(2025, 1, 1): 100.0,  # feeder inbound
                datetime.datetime(2025, 1, 2): 50.0,  # train inbound
            },
            result,
        )

    def test_recurring_schedule(self):
        # Feeder arrives every 7 days starting day 1
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="WeeklyFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        # Arrivals on Jan 1, Jan 8, and Jan 15 (within the 14-day scenario)
        expected = {datetime.datetime(2025, 1, 1) + datetime.timedelta(days=i): 0.0 for i in range(15)}
        expected[datetime.datetime(2025, 1, 1)] = 100.0
        expected[datetime.datetime(2025, 1, 8)] = 100.0
        expected[datetime.datetime(2025, 1, 15)] = 100.0
        self.assertEqual(expected, result)

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(direction="sideways")

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(period="year")

    def test_teu_to_boxes_conversion(self):
        # Use 40-foot containers (2 TEU each) so TEU factor = 2.0
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.0,
                ContainerLength.forty_feet: 1.0,
                ContainerLength.forty_five_feet: 0.0,
                ContainerLength.other: 0.0,
            }
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,  # 100 TEU = 50 boxes (40-foot = 2 TEU each)
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual({datetime.datetime(2025, 1, 1): 50.0}, result)

    def test_report_as_text(self):
        report = YardThroughputPreviewReport().get_report_as_text()
        self.assertIn("maximum daily yard throughput", report)
        self.assertIn("average daily yard throughput", report)

    def test_report_as_text_weekly(self):
        report = YardThroughputPreviewReport().get_report_as_text(period="week")
        self.assertIn("maximum weekly yard throughput", report)
        self.assertIn("average weekly yard throughput", report)

    def test_report_as_text_monthly(self):
        report = YardThroughputPreviewReport().get_report_as_text(period="month")
        self.assertIn("maximum monthly yard throughput", report)
        self.assertIn("average monthly yard throughput", report)

    def test_report_as_graph_no_data(self):
        report = YardThroughputPreviewReport()
        ax = report.get_report_as_graph()
        self.assertEqual(len(ax.lines), 0)
        self.assertTrue(any(text.get_text() == "No data" for text in ax.texts))

    def test_report_as_graph_with_data(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph()
            self.assertEqual("Preview of yard throughput", ax.get_title())
            self.assertGreater(len(ax.lines), 0)

    def test_report_as_graph_direction_inbound(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(direction="inbound")
            self.assertIn("(inbound)", ax.get_title())

    def test_report_as_graph_direction_outbound(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(direction="outbound")
            self.assertIn("(outbound)", ax.get_title())

    def test_report_as_graph_with_figsize(self):
        """figsize kwarg must be consumed, not passed through to the assert."""
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(figsize=(10, 5))
            self.assertIsNotNone(ax)
            # Verify the figure has the requested size
            width, height = ax.figure.get_size_inches()
            self.assertAlmostEqual(10, width)
            self.assertAlmostEqual(5, height)

    def test_get_average_throughput_no_schedules(self):
        self.assertEqual(0.0, self.preview.get_average_throughput())

    def test_get_average_throughput_daily(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # One arrival on day 1 with 100 TEU (= 100 boxes with 20-foot containers)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / 14 days = 7.14... boxes/day
        self.assertAlmostEqual(100.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_weekly(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days = 2 weeks
        # One arrival on day 1 with 100 TEU (= 100 boxes)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / 2 weeks = 50 boxes/week
        self.assertAlmostEqual(50.0, self.preview.get_average_throughput(period="week"))

    def test_get_average_throughput_monthly(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # One arrival on day 1 with 100 TEU (= 100 boxes)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / (14/30.44) months ≈ 217.4 boxes/month
        expected = 100.0 / (14 / 30.44)
        self.assertAlmostEqual(expected, self.preview.get_average_throughput(period="month"))

    def test_get_average_throughput_multiple_arrivals(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # Arrival 1: day 1, 100 TEU
        # Arrival 2: day 8, 50 TEU
        # Total: 150 TEU = 150 boxes
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="FeederService1",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TrainService1",
            vehicle_arrives_at=datetime.date(2025, 1, 8),
            vehicle_arrives_at_time=datetime.time(14, 0),
            average_vehicle_capacity=90,
            average_inbound_container_volume=50,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 150 boxes / 14 days = 10.71... boxes/day
        self.assertAlmostEqual(150.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_recurring_schedule(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # Feeder arrives every 7 days starting day 1: Jan 1, Jan 8, Jan 15 = 3 arrivals
        # Each brings 100 TEU = 100 boxes
        # Total: 300 boxes
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="WeeklyFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )
        # Average = 300 boxes / 14 days = 21.43... boxes/day
        self.assertAlmostEqual(300.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_invalid_period(self):
        with self.assertRaises(ValueError):
            self.preview.get_average_throughput(period="year")

    def test_report_as_graph_has_average_line(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph()
            self.assertEqual(2, len(ax.lines))
            self.assertEqual([100, 0, 100], list(ax.lines[0].get_ydata()))
            self.assertEqual("Estimated", ax.lines[0].get_label())
            self.assertAlmostEqual(200 / 3, ax.lines[1].get_ydata()[0])
            self.assertIn("66.7", report.get_report_as_text())
            self.assertEqual("Average (66.7 boxes)", ax.lines[1].get_label())

            inbound_ax = report.get_report_as_graph(direction="inbound")
            self.assertEqual(100, inbound_ax.lines[1].get_ydata()[0])
