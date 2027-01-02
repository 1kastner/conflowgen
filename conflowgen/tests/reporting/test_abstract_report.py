import datetime
import importlib.util
import shutil
import subprocess
import unittest
from unittest import mock

import matplotlib.pyplot as plt
import plotly.graph_objects

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.descriptive_datatypes import VehicleIdentifier
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.reporting import (
    AbstractReport,
    AbstractReportWithMatplotlib,
    AbstractReportWithPlotly,
)
from conflowgen.reporting.auto_reporter import AutoReporter
from conflowgen.reporting.output_style import DisplayAsMarkdown
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class _ConcreteReport(AbstractReport):
    """Concrete implementation for testing abstract base class methods."""

    @property
    def report_description(self) -> str:
        return "Test report"

    def get_report_as_text(self, **kwargs) -> str:
        return "test"

    def get_report_as_graph(self, **kwargs):
        return None

    def show_report_as_graph(self, **kwargs) -> None:
        pass


class TestAbstractReport(unittest.TestCase):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        now = datetime.datetime.now()
        ContainerFlowGenerationProperties.create(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
        )
        self.report = _ConcreteReport()

    def test_get_enum_or_enum_set_representation_none(self):
        result = AbstractReport._get_enum_or_enum_set_representation(None, ModeOfTransport)
        self.assertEqual(result, "all")

    def test_table_format_defaults_to_psql(self):
        self.assertEqual(AbstractReport.table_format, "psql")
        self.assertEqual(self.report.table_format, "psql")

    def test_format_as_table_uses_table_format_attribute(self):
        table = self.report._format_as_table(
            [["deep sea vessel", 42.0]], headers=["vehicle type", "capacity (in TEU)"], floatfmt=".1f"
        )
        self.assertIn("+---", table)  # psql style
        self.assertIn("| deep sea vessel |", table)

    def test_format_as_table_with_instance_table_format_override(self):
        self.report.table_format = "github"
        table = self.report._format_as_table(
            [["deep sea vessel", 42.0]], headers=["vehicle type", "capacity (in TEU)"], floatfmt=".1f"
        )
        self.assertNotIn("+---", table)
        self.assertIn("| deep sea vessel |", table)
        self.assertIn("---", table)  # Markdown table alignment row

    def test_auto_reporter_displays_spaced_markdown_tables(self):
        displayed_text = []
        reporter = AutoReporter(
            as_text=True,
            as_graph=False,
            display_text_func=displayed_text.append,
            display_in_markup_language="markdown",
            static_graphs=False,
            display_as_ipython_svg=False,
            start_date=None,
            end_date=None,
        )

        def table_report(report):
            first = report._format_as_table([["feeder", 42]], headers=["vehicle", "capacity"])
            second = report._format_as_table([["train", 10]], headers=["vehicle", "capacity"])
            return f"Before\n{first}\nBetween\n{second}\nAfter"

        with mock.patch.object(_ConcreteReport, "get_report_as_text", table_report):
            reporter.present_reports([_ConcreteReport])

        text = displayed_text[-1]
        self.assertIn("Before\n\n|", text)
        self.assertIn("|\n\nBetween\n\n|", text)
        self.assertIn("|\n\nAfter", text)
        self.assertNotIn("```", text)
        self.assertNotIn("+---", text)

    @unittest.skipUnless(
        shutil.which("pandoc") and importlib.util.find_spec("docutils"),
        "Pandoc and docutils are required to test Markdown conversion",
    )
    def test_markdown_tables_convert_without_empty_tables(self):
        from docutils import nodes
        from docutils.core import publish_doctree

        self.report.table_format = "github"
        first = self.report._format_as_table([["feeder", 42]], headers=["vehicle", "capacity"])
        second = self.report._format_as_table([["train", 10]], headers=["vehicle", "capacity"])
        displayed_text = []
        DisplayAsMarkdown(displayed_text.append).display_verbatim(f"Before\n{first}\nBetween\n{second}\nAfter")
        rst = subprocess.run(
            ["pandoc", "--from=markdown", "--to=rst"],
            input=displayed_text[0],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        tables = list(publish_doctree(rst).findall(nodes.table))
        self.assertEqual(len(tables), 2)
        self.assertTrue(all(list(table.findall(nodes.row)) for table in tables))

    def test_get_enum_or_enum_set_representation_all_string(self):
        result = AbstractReport._get_enum_or_enum_set_representation("all", ModeOfTransport)
        self.assertEqual(result, "all")

    def test_get_enum_or_enum_set_representation_string(self):
        result = AbstractReport._get_enum_or_enum_set_representation("truck", ModeOfTransport)
        self.assertEqual(result, "truck")

    def test_get_enum_or_enum_set_representation_single_enum(self):
        result = AbstractReport._get_enum_or_enum_set_representation(ModeOfTransport.truck, ModeOfTransport)
        self.assertEqual(result, str(ModeOfTransport.truck))

    def test_get_enum_or_enum_set_representation_iterable(self):
        result = AbstractReport._get_enum_or_enum_set_representation(
            {ModeOfTransport.truck, ModeOfTransport.train}, ModeOfTransport
        )
        self.assertIn("truck", result)
        self.assertIn("train", result)
        self.assertIn(" & ", result)

    def test_get_enum_or_enum_set_representation_fallback(self):
        # Pass a non-enum, non-iterable value (e.g., an integer) to hit the fallback
        result = AbstractReport._get_enum_or_enum_set_representation(42, ModeOfTransport)
        self.assertEqual(result, "42")

    def test_get_vehicle_representation(self):
        result = self.report._get_vehicle_representation(ModeOfTransport.truck)
        self.assertEqual(result, str(ModeOfTransport.truck))

    def test_get_storage_requirement_representation(self):
        result = self.report._get_storage_requirement_representation(StorageRequirement.standard)
        self.assertEqual(result, str(StorageRequirement.standard))

    def test_get_datetime_representation_none(self):
        result = AbstractReport._get_datetime_representation(None)
        self.assertEqual(result, "none")

    def test_get_datetime_representation(self):
        dt = datetime.datetime(2025, 1, 1, 12, 30, 45, 123456)
        result = AbstractReport._get_datetime_representation(dt)
        self.assertEqual(result, "2025-01-01T12:30:00")

    def test_vehicle_identifier_to_text_non_truck(self):
        identifier = VehicleIdentifier(
            id=1,
            mode_of_transport=ModeOfTransport.feeder,
            service_name="TestService",
            vehicle_name="TestVessel",
            vehicle_arrival_time=datetime.datetime(2025, 1, 1, 12, 0),
        )
        result = AbstractReport._vehicle_identifier_to_text(identifier)
        self.assertEqual(result, "feeder-TestService-TestVessel")

    def test_vehicle_identifier_to_text_truck(self):
        identifier = VehicleIdentifier(
            id=1,
            mode_of_transport=ModeOfTransport.truck,
            service_name=None,
            vehicle_name=None,
            vehicle_arrival_time=datetime.datetime(2025, 1, 1, 12, 30, 45, 123456),
        )
        result = AbstractReport._vehicle_identifier_to_text(identifier)
        # Should use arrival time, microseconds stripped
        self.assertIn("truck", result)
        self.assertIn("2025-01-01 12:30:45", result)
        self.assertNotIn("123456", result)

    def test_vehicle_identifier_to_text_truncation(self):
        # Create a very long name that exceeds maximum_length_for_readable_name (50)
        identifier = VehicleIdentifier(
            id=1,
            mode_of_transport=ModeOfTransport.deep_sea_vessel,
            service_name="VeryLongServiceNameThatExceedsFiftyCharacters",
            vehicle_name="AnotherVeryLongVesselName",
            vehicle_arrival_time=datetime.datetime(2025, 1, 1, 12, 0),
        )
        result = AbstractReport._vehicle_identifier_to_text(identifier)
        self.assertTrue(result.endswith("..."))
        self.assertLessEqual(len(result), 50)


class _ConcreteMatplotlibReport(AbstractReportWithMatplotlib):
    @property
    def report_description(self) -> str:
        return "Test matplotlib report"

    def get_report_as_text(self, **kwargs) -> str:
        return "test"

    def get_report_as_graph(self, **kwargs):
        return None


class TestAbstractReportWithMatplotlib(unittest.TestCase):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        now = datetime.datetime.now()
        ContainerFlowGenerationProperties.create(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
        )
        self.report = _ConcreteMatplotlibReport()

    def test_matplotlib_background_defaults_are_transparent(self):
        figure, axes = plt.subplots()
        self.addCleanup(plt.close, figure)

        self.assertEqual(figure.get_facecolor()[-1], 0)
        self.assertEqual(axes.get_facecolor()[-1], 0)
        self.assertTrue(plt.rcParams["savefig.transparent"])

    @mock.patch("matplotlib.pyplot.show")
    def test_show_report_as_graph_preserves_transparent_background(self, _mock_show):
        figure_colors = []

        def create_figure(**_kwargs):
            figure, _axes = plt.subplots()
            figure_colors.append(figure.get_facecolor()[-1])
            plt.close(figure)

        with mock.patch.object(self.report, "get_report_as_graph", side_effect=create_figure):
            self.report.show_report_as_graph()

        self.assertEqual(figure_colors, [0])

    @mock.patch("matplotlib.pyplot.show")
    def test_show_report_as_graph(self, mock_show):
        self.report.show_report_as_graph()
        mock_show.assert_called_once_with(block=True)

    @mock.patch("matplotlib.pyplot.show")
    def test_show_report_as_graph_ignores_static_kwargs(self, mock_show):
        self.report.show_report_as_graph(static=True, display_as_ipython_svg=True)
        mock_show.assert_called_once_with(block=True)


class _ConcretePlotlyReport(AbstractReportWithPlotly):
    @property
    def report_description(self) -> str:
        return "Test plotly report"

    def get_report_as_text(self, **kwargs) -> str:
        return "test"

    def get_report_as_graph(self, **kwargs):
        return mock.Mock()


class TestAbstractReportWithPlotly(unittest.TestCase):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        now = datetime.datetime.now()
        ContainerFlowGenerationProperties.create(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
        )
        self.report = _ConcretePlotlyReport()

    def test_show_report_as_graph_default(self):
        mock_fig = mock.Mock()
        with mock.patch.object(self.report, "get_report_as_graph", return_value=mock_fig):
            self.report.show_report_as_graph()
        mock_fig.show.assert_called_once()

    def test_show_report_as_graph_static(self):
        mock_fig = mock.Mock()
        with mock.patch.object(self.report, "get_report_as_graph", return_value=mock_fig), mock.patch.object(
            self.report, "_show_static_fig"
        ) as mock_static:
            self.report.show_report_as_graph(static=True)
        mock_static.assert_called_once_with(mock_fig)
        mock_fig.show.assert_not_called()

    def test_show_report_as_graph_ipython_svg(self):
        mock_fig = mock.Mock()
        with mock.patch.object(self.report, "get_report_as_graph", return_value=mock_fig), mock.patch.object(
            self.report, "_display_ipython_svg"
        ) as mock_svg:
            self.report.show_report_as_graph(display_as_ipython_svg=True)
        mock_svg.assert_called_once_with(mock_fig)
        mock_fig.show.assert_not_called()

    def test_show_report_as_graph_multiple_figures(self):
        mock_fig1 = mock.Mock()
        mock_fig2 = mock.Mock()
        with mock.patch.object(self.report, "get_report_as_graph", return_value=[mock_fig1, mock_fig2]):
            self.report.show_report_as_graph()
        mock_fig1.show.assert_called_once()
        mock_fig2.show.assert_called_once()

    def test_set_transparent_background(self):
        fig = plotly.graph_objects.Figure()
        AbstractReportWithPlotly._set_transparent_background(fig)

        self.assertEqual(fig.layout.paper_bgcolor, "rgba(0,0,0,0)")
        self.assertEqual(fig.layout.plot_bgcolor, "rgba(0,0,0,0)")

    def test_create_empty_figure(self):
        fig = AbstractReportWithPlotly._create_empty_figure()
        self.assertIsNotNone(fig)
        self.assertEqual(len(fig.data), 0)
        self.assertEqual(len(fig.layout.annotations), 1)
        self.assertEqual(fig.layout.annotations[0].text, "No data available")
        self.assertEqual(fig.layout.paper_bgcolor, "rgba(0,0,0,0)")
        self.assertEqual(fig.layout.plot_bgcolor, "rgba(0,0,0,0)")


if __name__ == "__main__":
    unittest.main()
