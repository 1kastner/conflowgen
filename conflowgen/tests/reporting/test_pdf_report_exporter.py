import datetime
import tempfile
import typing
from pathlib import Path
from unittest import mock

import matplotlib.figure
import matplotlib.pyplot as plt
import plotly.graph_objects

from conflowgen.reporting.pdf_report_exporter import PdfReportExporter
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib


class MatplotlibAxesReport:
    report_description = "A report with several axes belonging to one figure."

    def get_report_as_graph(self, **kwargs):
        assert not kwargs
        _figure, axes = plt.subplots(2, 1, figsize=(15, 3))
        return axes


class PlotlyCollectionReport:
    report_description = "A report with two Plotly figures."

    def get_report_as_graph(self, **kwargs):
        assert not kwargs
        return [
            plotly.graph_objects.Figure(layout={"width": 1200, "height": 600}),
            plotly.graph_objects.Figure(layout={"width": 400, "height": 400}),
        ]


class SankeyReport:
    report_description = "A report with a Sankey diagram."

    def get_report_as_graph(self, **kwargs):
        assert not kwargs
        figure = plotly.graph_objects.Figure(
            data=[plotly.graph_objects.Sankey()],
            layout={
                "title_text": (
                    "Container flow from vehicle type A to B as defined by "
                    "generated containers (in containers)"
                ),
                "font_size": 10,
                "width": 400,
                "height": 400,
            },
        )
        self.figure = figure
        return figure


class ReportWithoutGraph:
    report_description = "A report without a graph."

    def get_report_as_graph(self, **kwargs):
        raise NotImplementedError


class DateAwareReport:
    report_description = "A report receiving an optional date filter."
    received_kwargs: typing.ClassVar[list] = []

    def get_report_as_graph(self, **kwargs):
        self.received_kwargs.append(kwargs)
        figure, _axis = plt.subplots()
        return figure


class TestPdfReportExporter(UnitTestCaseWithMatplotlib):
    @staticmethod
    def _svg_bytes(*_args, **_kwargs):
        return b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'

    @staticmethod
    def _write_markdown(markdown_path, reports, **kwargs):
        report_kwargs = PdfReportExporter._get_report_kwargs(
            kwargs.get("start_date"), kwargs.get("end_date")
        )
        PdfReportExporter._write_markdown(
            markdown_path,
            reports,
            kwargs.get("title", "Test report"),
            kwargs.get("scenario_name"),
            kwargs.get("start_date"),
            kwargs.get("end_date"),
            report_kwargs,
        )

    def test_title_page_contains_packaged_logo(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            self._write_markdown(markdown_path, [ReportWithoutGraph])
            markdown = markdown_path.read_text(encoding="utf-8")
            logo_bytes = (
                markdown_path.parent / PdfReportExporter.logo_file_name
            ).read_bytes()

        self.assertIn("![](conflowgen_logo_large.png){width=3in .logo}", markdown)
        self.assertTrue(logo_bytes.startswith(b"\x89PNG"))

    def test_markdown_uses_a4_and_exports_tightly_bounded_svg(self):
        original_savefig = matplotlib.figure.Figure.savefig
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            with mock.patch.object(
                matplotlib.figure.Figure, "savefig", autospec=True
            ) as savefig:
                savefig.side_effect = original_savefig
                self._write_markdown(markdown_path, [MatplotlibAxesReport])
            markdown = markdown_path.read_text(encoding="utf-8")
            svg = (
                markdown_path.parent / "figures" / "report_001_figure_001.svg"
            ).read_text(encoding="utf-8")

        self.assertIn("papersize: a4", markdown)
        self.assertIn('geometry: "a4paper,margin=20mm"', markdown)
        self.assertIn("## Matplotlib Axes Report", markdown)
        self.assertIn(MatplotlibAxesReport.report_description, markdown)
        self.assertIn("report_001_figure_001.svg", markdown)
        self.assertIn("<svg", svg)
        self.assertEqual(savefig.call_args.kwargs["format"], "svg")
        self.assertEqual(savefig.call_args.kwargs["bbox_inches"], "tight")
        self.assertTrue(savefig.call_args.kwargs["transparent"])

    def test_vehicle_instance_pdf_layout_uses_two_columns(self):
        figure, axes = plt.subplots(8, figsize=(7, 32))

        PdfReportExporter._arrange_vehicle_instance_subplots(figure)

        self.assertEqual(tuple(figure.get_size_inches()), (8, 10))
        for axis in axes:
            number_rows, number_columns = axis.get_subplotspec().get_geometry()[:2]
            self.assertEqual((number_rows, number_columns), (4, 2))

    def test_plotly_collection_exports_native_images_to_shared_markdown(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            with mock.patch.object(
                plotly.graph_objects.Figure,
                "to_image",
                side_effect=self._svg_bytes,
            ) as to_image:
                self._write_markdown(markdown_path, [PlotlyCollectionReport])
            markdown = markdown_path.read_text(encoding="utf-8")

        self.assertEqual(
            to_image.call_args_list,
            [
                mock.call(format="svg", width=1200, height=600, scale=1),
                mock.call(format="svg", width=400, height=400, scale=1),
            ],
        )
        self.assertIn("## Plotly Collection Report", markdown)
        self.assertIn("report_001_figure_001.svg", markdown)
        self.assertIn("report_001_figure_002.svg", markdown)
        self.assertIn("width=6.693in height=3.346in", markdown)
        self.assertIn("width=4.167in height=4.167in", markdown)
        self.assertLess(
            markdown.index(PlotlyCollectionReport.report_description),
            markdown.index("report_001_figure_001.svg"),
        )

    def test_sankey_font_is_increased_only_for_pdf_export(self):
        report = SankeyReport()
        graph = report.get_report_as_graph()
        exported_font_sizes = []
        exported_margins = []
        exported_titles = []
        exported_backgrounds = []

        def export_svg(*args, **_kwargs):
            figure = args[0]
            exported_backgrounds.append(
                (figure.layout.paper_bgcolor, figure.layout.plot_bgcolor)
            )
            exported_font_sizes.append(figure.layout.font.size)
            exported_margins.append(figure.layout.margin)
            exported_titles.append(figure.layout.title.text)
            return self._svg_bytes()

        with tempfile.TemporaryDirectory() as temporary_directory:
            figure_path = Path(temporary_directory) / "sankey.svg"
            with mock.patch.object(
                plotly.graph_objects.Figure,
                "to_image",
                autospec=True,
                side_effect=export_svg,
            ):
                PdfReportExporter._write_plotly_graph(figure_path, graph)

        self.assertEqual(exported_font_sizes, [16])
        self.assertEqual(
            exported_backgrounds, [("rgba(0,0,0,0)", "rgba(0,0,0,0)")]
        )
        self.assertEqual(graph.layout.paper_bgcolor, None)
        self.assertEqual(graph.layout.plot_bgcolor, None)
        self.assertEqual(graph.layout.font.size, 10)
        margin = exported_margins[0]
        self.assertEqual(
            (margin.l, margin.r, margin.t, margin.b),
            (200, 220, 120, 100),
        )
        self.assertIn("<br>", exported_titles[0])
        self.assertIn("(in containers)", exported_titles[0].replace("<br>", " "))

    def test_plotly_failure_adds_install_warning_and_keeps_report(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            with mock.patch.object(
                plotly.graph_objects.Figure,
                "to_image",
                side_effect=Exception("Chrome is unavailable"),
            ):
                self._write_markdown(markdown_path, [PlotlyCollectionReport])
            markdown = markdown_path.read_text(encoding="utf-8")

        self.assertEqual(markdown.count("*Warning: Static Plotly export failed."), 2)
        self.assertIn("Install Chrome with 'plotly_get_chrome -y'", markdown)
        self.assertNotIn("report_001_figure_001.svg", markdown)

    def test_missing_graph_adds_note_to_markdown(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            self._write_markdown(markdown_path, [ReportWithoutGraph])
            markdown = markdown_path.read_text(encoding="utf-8")

        self.assertIn("A report without a graph.", markdown)
        self.assertIn("*No graph version of this report is implemented.*", markdown)

    def test_date_filter_is_forwarded_and_written_to_markdown(self):
        DateAwareReport.received_kwargs = []
        start_date = datetime.datetime(2025, 1, 1)
        end_date = datetime.datetime(2025, 1, 31)
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            self._write_markdown(
                markdown_path,
                [DateAwareReport],
                start_date=start_date,
                end_date=end_date,
            )
            markdown = markdown_path.read_text(encoding="utf-8")

        expected_kwargs = {"start_date": start_date, "end_date": end_date}
        self.assertEqual(DateAwareReport.received_kwargs, [expected_kwargs])
        self.assertIn(
            "**Analysis filter:** 2025-01-01T00:00:00 to 2025-01-31T00:00:00",
            markdown,
        )

    def test_export_compiles_markdown_through_html(self):
        captured = {"commands": []}

        def run_command(command, **kwargs):
            captured["commands"].append(command)
            captured["cwd"] = kwargs["cwd"]
            if command[0] == "pandoc":
                markdown_path = Path(kwargs["cwd"]) / command[1]
                captured["markdown"] = markdown_path.read_text(encoding="utf-8")
                captured["css"] = (markdown_path.parent / "report.css").read_text(
                    encoding="utf-8"
                )
                html_name = command[-1].split("=", maxsplit=1)[1]
                (markdown_path.parent / html_name).write_text(
                    "<html>report</html>", encoding="utf-8"
                )
            else:
                output_argument = next(
                    argument
                    for argument in command
                    if argument.startswith("--print-to-pdf=")
                )
                output_path = Path(output_argument.split("=", maxsplit=1)[1])
                output_path.write_bytes(b"%PDF mock")
            return mock.Mock()

        def write_mock_pdf(_content, output):
            output.write_bytes(b"%PDF mock")

        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "report.pdf"
            with mock.patch(
                "conflowgen.reporting.pdf_report_exporter.shutil.which",
                return_value="pandoc",
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.Chromium.find_browser",
                return_value="chrome",
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.subprocess.run",
                side_effect=run_command,
            ), mock.patch.object(
                PdfReportExporter,
                "_add_page_numbers",
                side_effect=write_mock_pdf,
            ):
                PdfReportExporter.export(
                    [ReportWithoutGraph], str(output_path), "Test report"
                )
            self.assertEqual(output_path.read_bytes(), b"%PDF mock")

        pandoc_command, chrome_command = captured["commands"]
        self.assertEqual(pandoc_command[:2], ["pandoc", "report.md"])
        self.assertIn("--to=html5", pandoc_command)
        self.assertIn("--section-divs", pandoc_command)
        self.assertIn("--embed-resources", pandoc_command)
        self.assertIn("@page { size: A4; margin: 20mm; }", captured["css"])
        self.assertIn("section.level2 { break-before: page; }", captured["css"])
        self.assertIn(
            "img.logo { display: block; margin-left: auto; margin-right: auto; }",
            captured["css"],
        )
        self.assertEqual(chrome_command[0], "chrome")
        self.assertIn("--headless", chrome_command)
        self.assertIn("--no-pdf-header-footer", chrome_command)
        self.assertTrue(chrome_command[-1].startswith("file:///"))
        self.assertTrue(chrome_command[-1].endswith("report.html"))
        self.assertIn("papersize: a4", captured["markdown"])
        self.assertTrue(captured["cwd"].name.startswith(".conflowgen_report_"))

    def test_no_table_of_contents_is_written(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            markdown_path = Path(temporary_directory) / "report.md"
            self._write_markdown(
                markdown_path, [ReportWithoutGraph, MatplotlibAxesReport]
            )
            markdown = markdown_path.read_text(encoding="utf-8")

        self.assertNotIn("Table of Contents", markdown)
        self.assertNotIn("#report-001", markdown)
        self.assertNotIn("#report-002", markdown)

    def test_page_numbers_are_added_to_pdf(self):
        from pypdf import PdfReader
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        with tempfile.TemporaryDirectory() as temporary_directory:
            content_path = Path(temporary_directory) / "content.pdf"
            output_path = Path(temporary_directory) / "report.pdf"
            content = canvas.Canvas(str(content_path), pagesize=A4)
            content.showPage()
            content.drawString(50, 750, "First Report")
            content.showPage()
            content.showPage()
            content.drawString(50, 750, "Second Report")
            content.showPage()
            content.save()

            PdfReportExporter._add_page_numbers(content_path, output_path)
            reader = PdfReader(output_path)
            page_texts = [page.extract_text() for page in reader.pages]

        self.assertEqual(len(page_texts), 4)
        self.assertIn("First Report", page_texts[1])
        self.assertIn("Second Report", page_texts[3])
        for page_number, page_text in enumerate(page_texts, start=1):
            self.assertIn(str(page_number), page_text)

    def test_missing_pandoc_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "report.pdf"
            with mock.patch(
                "conflowgen.reporting.pdf_report_exporter.shutil.which",
                return_value=None,
            ):
                with self.assertRaisesRegex(RuntimeError, "requires Pandoc"):
                    PdfReportExporter.export(
                        [ReportWithoutGraph], str(output_path), "Test report"
                    )

            self.assertFalse(output_path.exists())
            self.assertFalse(output_path.with_suffix(".html").exists())

    def test_chromium_pdf_printing_disables_sandbox_on_posix(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            html_path = Path(temporary_directory) / "report.html"
            output_path = Path(temporary_directory) / "report.pdf"
            with mock.patch(
                "conflowgen.reporting.pdf_report_exporter.Chromium.find_browser",
                return_value="chrome",
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.os.name", "posix"
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.subprocess.run"
            ) as run_command:
                PdfReportExporter._print_html_to_pdf(html_path, output_path)

        command = run_command.call_args.args[0]
        self.assertIn("--no-sandbox", command)

    def test_missing_chrome_has_actionable_error(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "report.pdf"
            with mock.patch(
                "conflowgen.reporting.pdf_report_exporter.shutil.which",
                return_value="pandoc",
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.Chromium.find_browser",
                return_value=None,
            ), mock.patch(
                "conflowgen.reporting.pdf_report_exporter.subprocess.run"
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "requires Chrome or Chromium"
                ):
                    PdfReportExporter.export(
                        [MatplotlibAxesReport], str(output_path), "Test report"
                    )

            self.assertFalse(output_path.exists())
            self.assertFalse(output_path.with_suffix(".html").exists())

    def test_existing_output_is_preserved_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = Path(temporary_directory) / "report.pdf"
            output_path.write_bytes(b"existing content")

            with self.assertRaises(FileExistsError):
                PdfReportExporter.export(
                    [ReportWithoutGraph], str(output_path), "Test report"
                )

            self.assertEqual(output_path.read_bytes(), b"existing content")
