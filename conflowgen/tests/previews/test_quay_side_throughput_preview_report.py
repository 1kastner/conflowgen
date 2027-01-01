import datetime
import unittest
from unittest import mock

import matplotlib.pyplot as plt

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
from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.quay_side_throughput_preview_report import (
    QuaySideThroughputPreviewReport,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestQuaySideThroughputPreviewReport(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                ModeOfTransportDistribution,
                ContainerLengthDistribution,
                ContainerFlowGenerationProperties,
                TruckArrivalDistribution,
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
                ContainerLength.twenty_feet: 0,
                ContainerLength.forty_feet: 1,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=now, end_date=now + datetime.timedelta(weeks=2)
        )  # mostly use default values

        self.preview_report = QuaySideThroughputPreviewReport()

    def test_report_with_no_schedules_as_graph(self):
        """Not throwing an exception is sufficient"""
        axes = self.preview_report.get_report_as_graph()
        self.assertIsNotNone(axes)

    def test_report_with_schedules_as_graph(self):
        """Not throwing an exception is sufficient for now"""
        one_week_later = datetime.datetime.now() + datetime.timedelta(weeks=1)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=one_week_later.date(),
            vehicle_arrives_at_time=one_week_later.time(),
            average_vehicle_capacity=400,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        axes = self.preview_report.get_report_as_graph()
        self.assertIsNotNone(axes)
        self.assertEqual(axes.lines[0].get_label(), "Estimated (total: 222.00)")
        self.assertEqual(axes.get_legend().get_texts()[0].get_text(), "Estimated (total: 222.00)")

    def test_graph_total_sums_all_periods_on_supplied_axes(self):
        throughput = {
            datetime.datetime(2025, 1, 1): 12.5,
            datetime.datetime(2025, 1, 2): 34.75,
        }
        figure, axes = plt.subplots()
        self.addCleanup(plt.close, figure)
        with mock.patch.object(
            self.preview_report, "_get_throughput_over_time", return_value=throughput
        ):
            result = self.preview_report.get_report_as_graph(ax=axes)

        self.assertIs(result, axes)
        self.assertEqual(axes.get_legend().get_texts()[0].get_text(), "Estimated (total: 47.25)")
        self.assertAlmostEqual(23.625, axes.lines[1].get_ydata()[0])
        self.assertEqual("Average (23.6 boxes)", axes.lines[1].get_label())
        self.assertEqual("Number of boxes (daily count)", axes.get_ylabel())

    def test_graph_no_data_respects_size_and_supplied_axes(self):
        axes = self.preview_report.get_report_as_graph(figsize=(8, 4))
        self.addCleanup(plt.close, axes.figure)
        self.assertEqual((8, 4), tuple(axes.figure.get_size_inches()))
        self.assertTrue(any(text.get_text() == "No data" for text in axes.texts))
        result = self.preview_report.get_report_as_graph(ax=axes, figsize=(12, 6))
        self.assertIs(result, axes)
        self.assertEqual((8, 4), tuple(axes.figure.get_size_inches()))

    def test_text_report(self):
        # pylint: disable=protected-access
        two_days_later = datetime.datetime.now() + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=24000,
            average_inbound_container_volume=24000,
        )
        report = self.preview_report.get_report_as_text()

        expected_report = """
+------------------------------+--------------------------+
|   discharged (in containers) |   loaded (in containers) |
|------------------------------+--------------------------|
|                        12000 |                     5760 |
+------------------------------+--------------------------+
(rounding errors might exist)
"""
        self.assertEqual(report, expected_report)
