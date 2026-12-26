import datetime
import io
import os
import re
import tempfile
import typing
from unittest import mock

import matplotlib.pyplot as plt
import plotly.graph_objects

from conflowgen.reporting.pdf_report_exporter import PdfReportExporter
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib


class MatplotlibAxesReport:
    report_description = "A report with several axes belonging to one figure."

    def get_report_as_text(self, **kwargs):
        assert not kwargs
        return "vehicle    capacity\nfeeder          100"

    def get_report_as_graph(self, **kwargs):
        assert not kwargs
        _figure, axes = plt.subplots(2, 1)
        return axes


class PlotlyCollectionReport:
    report_description = "A report with two Plotly figures."

    def get_report_as_text(self, **kwargs):
        assert not kwargs
        return "flow    value\nA -> B     10"

    def get_report_as_graph(self, **kwargs):
        assert not kwargs
        return [plotly.graph_objects.Figure(), plotly.graph_objects.Figure()]


class TextOnlyReport:
    report_description = "A report without a graph."

    def get_report_as_text(self, **kwargs):
        assert not kwargs
        return "Text output"

    def get_report_as_graph(self, **kwargs):
        raise NotImplementedError


class DateAwareReport:
    report_description = "A report receiving an optional date filter."
    received_kwargs: typing.ClassVar[list] = []

    def get_report_as_text(self, **kwargs):
        self.received_kwargs.append(kwargs)
        return "Filtered text output"

    def get_report_as_graph(self, **kwargs):
        self.received_kwargs.append(kwargs)
        figure, _axis = plt.subplots()
        return figure


class TestPdfReportExporter(UnitTestCaseWithMatplotlib):
    @staticmethod
    def _png_bytes(*_args, **_kwargs):
        image = io.BytesIO()
        plt.imsave(image, [[0.5]], format="png")
        return image.getvalue()

    @staticmethod
    def _page_count(pdf_content):
        return len(re.findall(rb"/Type\s*/Page\b", pdf_content))

    def test_matplotlib_axes_array_produces_single_graph_page(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = os.path.join(temporary_directory, "report.pdf")
            with mock.patch("matplotlib.pyplot.show") as show:
                PdfReportExporter().export(
                    [MatplotlibAxesReport], output_path, "Test report"
                )
            with open(output_path, "rb") as pdf_file:
                pdf_content = pdf_file.read()

        show.assert_not_called()
        self.assertTrue(pdf_content.startswith(b"%PDF"))
        self.assertEqual(self._page_count(pdf_content), 3)

    def test_plotly_collection_produces_one_page_per_figure(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = os.path.join(temporary_directory, "report.pdf")
            with mock.patch.object(
                plotly.graph_objects.Figure,
                "to_image",
                side_effect=self._png_bytes,
            ) as to_image:
                PdfReportExporter().export(
                    [PlotlyCollectionReport], output_path, "Test report"
                )
            with open(output_path, "rb") as pdf_file:
                pdf_content = pdf_file.read()

        self.assertEqual(to_image.call_count, 2)
        self.assertEqual(self._page_count(pdf_content), 4)

    def test_missing_graph_adds_note_to_text_pages(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = os.path.join(temporary_directory, "report.pdf")
            with mock.patch.object(
                PdfReportExporter, "_write_text_pages", autospec=True
            ) as write_text_pages:
                PdfReportExporter().export(
                    [TextOnlyReport], output_path, "Test report"
                )

        self.assertEqual(
            write_text_pages.call_args.args[-1],
            "No graph version of this report is implemented.",
        )

    def test_date_filter_is_forwarded_to_text_and_graph(self):
        DateAwareReport.received_kwargs = []
        start_date = datetime.datetime(2025, 1, 1)
        end_date = datetime.datetime(2025, 1, 31)
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = os.path.join(temporary_directory, "report.pdf")
            PdfReportExporter().export(
                [DateAwareReport],
                output_path,
                "Test report",
                start_date=start_date,
                end_date=end_date,
            )

        expected_kwargs = {"start_date": start_date, "end_date": end_date}
        self.assertEqual(
            DateAwareReport.received_kwargs, [expected_kwargs, expected_kwargs]
        )

    def test_existing_output_is_preserved_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_path = os.path.join(temporary_directory, "report.pdf")
            with open(output_path, "wb") as pdf_file:
                pdf_file.write(b"existing content")

            with self.assertRaises(FileExistsError):
                PdfReportExporter().export(
                    [TextOnlyReport], output_path, "Test report"
                )

            with open(output_path, "rb") as pdf_file:
                self.assertEqual(pdf_file.read(), b"existing content")
