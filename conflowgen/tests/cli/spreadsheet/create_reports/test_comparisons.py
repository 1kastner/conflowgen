import datetime
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.api.port_call_manager import PortCallManager
from conflowgen.cli.spreadsheet import create_comparisons
from conflowgen.cli.spreadsheet.create_reports import create_comparisons_pdf
from conflowgen.comparisons import (
    QuaySideThroughputComparisonReport,
    RailGateThroughputComparisonReport,
    TruckGateThroughputComparisonReport,
    YardCapacityComparisonReport,
    YardThroughputComparisonReport,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.reporting.pdf_report_exporter import PdfReportExporter
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib


class TestCreateComparisonsPdf(unittest.TestCase):
    @mock.patch("conflowgen.cli.spreadsheet.create_reports.PdfReportExporter")
    def test_exports_all_five_comparisons(self, exporter):
        create_comparisons_pdf("reports/scenario.v2", overwrite=True, scenario_name="Demo")
        exporter.export.assert_called_once_with(
            [
                QuaySideThroughputComparisonReport,
                TruckGateThroughputComparisonReport,
                RailGateThroughputComparisonReport,
                YardCapacityComparisonReport,
                YardThroughputComparisonReport,
            ],
            "reports/scenario.v2_comparisons.pdf",
            title="ConFlowGen Comparisons",
            scenario_name="Demo",
            overwrite=True,
        )


class TestCreateComparisonsIntegration(UnitTestCaseWithMatplotlib):
    def tearDown(self):
        if database_proxy.obj is not None:
            database_proxy.obj.close()
            database_proxy.initialize(None)
        DataSummariesCache.reset_cache()
        super().tearDown()

    def test_generates_all_comparison_figures_from_existing_scenario(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        output_directory = temporary_directory.name
        source = Path(output_directory) / "scenario.v2.sqlite"
        chooser = DatabaseChooser()
        chooser.create_new_sqlite_database(str(source))
        start_date = datetime.date(2025, 1, 6)
        manager = ContainerFlowGenerationManager()
        manager.set_properties(
            name="Comparison test",
            start_date=start_date,
            end_date=start_date + datetime.timedelta(days=7),
        )
        PortCallManager().add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.feeder,
            service_name="PDF test service",
            vehicle_arrives_at=start_date,
            vehicle_arrives_at_time=datetime.time(6),
            average_vehicle_capacity=100,
            average_inbound_container_volume=20,
            vehicle_arrives_every_k_days=7,
        )
        manager.generate(seed=42)
        container_count = Container.select().count()
        self.assertGreater(container_count, 0)
        chooser.close_current_connection()

        def inspect_markdown(markdown_path, output_path):
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertIn("**Scenario:** Comparison test", markdown)
            for heading in (
                "Quay Side Throughput Comparison Report",
                "Truck Gate Throughput Comparison Report",
                "Rail Gate Throughput Comparison Report",
                "Yard Capacity Comparison Report",
                "Yard Throughput Comparison Report",
            ):
                self.assertIn(f"## {heading}", markdown)
            self.assertEqual(len(list((markdown_path.parent / "figures").glob("*.svg"))), 5)
            output_path.write_bytes(b"test PDF")

        # Exercise the real database, five comparison adapters, plotting and Markdown export.
        # Only the external Pandoc/Chromium conversion step is replaced.
        with mock.patch.object(PdfReportExporter, "_compile_report", side_effect=inspect_markdown):
            create_comparisons(str(source))
            output = Path(output_directory) / "scenario.v2_comparisons.pdf"
            self.assertEqual(output.read_bytes(), b"test PDF")
            self.assertEqual(Container.select().count(), container_count)
            with self.assertRaises(FileExistsError):
                create_comparisons(str(source))
            create_comparisons(str(source), overwrite=True)
            self.assertEqual(Container.select().count(), container_count)

