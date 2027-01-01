import datetime
from unittest import mock

from conflowgen.analyses.terminal_throughput_analysis_report import (
    TerminalThroughputAnalysisReport,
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
from conflowgen.previews.terminal_throughput_preview_report import (
    TerminalThroughputPreviewReport,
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

    def test_invalid_units_are_rejected_by_both_reports_before_calculation(self):
        preview_report = TerminalThroughputPreviewReport()
        with (
            mock.patch.object(self.report.analysis, "get_throughput_comparison") as analysis_calculation,
            mock.patch.object(preview_report.preview, "get_throughput_comparison") as preview_calculation,
            mock.patch.object(preview_report.preview, "get_throughput_breakdown") as preview_breakdown,
        ):
            for report in (self.report, preview_report):
                for method in (report.get_report_as_text, report.get_report_as_graph):
                    with self.subTest(report=type(report).__name__, method=method.__name__):
                        with self.assertRaisesRegex(ValueError, "Invalid unit 'invalid'"):
                            method(unit="invalid")
            analysis_calculation.assert_not_called()
            preview_calculation.assert_not_called()
            preview_breakdown.assert_not_called()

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

    def test_preview_and_analysis_use_the_same_stacked_chart(self):
        area = AreaThroughput
        comparison = TerminalThroughputAnalysisResult(
            quayside=DirectionalThroughput(area(1, 2), area(3, 4)),
            yard=YardThroughputByFlowDirection(area(5, 6), area(7, 8), area(9, 10), area(11, 12)),
            truck_gate=DirectionalThroughput(area(13, 14), area(15, 16)),
            rail_gate=DirectionalThroughput(area(17, 18), area(19, 20)),
        )
        preview_report = TerminalThroughputPreviewReport()
        with (
            mock.patch.object(self.report.analysis, "get_throughput_comparison", return_value=comparison),
            mock.patch.object(preview_report.preview, "get_throughput_breakdown", return_value=comparison),
        ):
            for unit in ("containers", "teu"):
                with self.subTest(unit=unit):
                    actual_ax = self.report.get_report_as_graph(period="week", unit=unit, figsize=(9, 5))
                    preview_ax = preview_report.get_report_as_graph(period="week", unit=unit, figsize=(9, 5))
                    self.assertEqual((9, 5), tuple(preview_ax.figure.get_size_inches()))
                    self.assertEqual(actual_ax.get_xlabel(), preview_ax.get_xlabel())
                    self.assertEqual(
                        [text.get_text() for text in actual_ax.get_legend().get_texts()],
                        [text.get_text() for text in preview_ax.get_legend().get_texts()],
                    )
                    self.assertEqual(
                        [patch.get_width() for patch in actual_ax.patches],
                        [patch.get_width() for patch in preview_ax.patches],
                    )
                    self.assertEqual(
                        [patch.get_x() for patch in actual_ax.patches],
                        [patch.get_x() for patch in preview_ax.patches],
                    )
                    self.assertEqual(24, len(preview_ax.patches))
                    values = list(range(1, 21, 2)) if unit == "containers" else list(range(2, 21, 2))
                    self.assertEqual(
                        [
                            values[0], 0, values[6], values[8],
                            values[1], 0, values[7], values[9],
                            0, values[2], 0, 0,
                            0, values[3], 0, 0,
                            0, values[4], 0, 0,
                            0, values[5], 0, 0,
                        ],
                        [patch.get_width() for patch in preview_ax.patches],
                    )
                    self.assertEqual(f"Throughput ({unit}) per week", preview_ax.get_xlabel())
                    self.assertIs(
                        preview_ax,
                        preview_report.get_report_as_graph(period="week", unit=unit, ax=preview_ax),
                    )

        with self.assertRaises(ValueError):
            preview_report.get_report_as_graph(unit="invalid")
