import unittest
from unittest import mock

from conflowgen.cli.spreadsheet.create_reports import create_previews_pdf


class TestCreatePreviewsPdf(unittest.TestCase):
    def setUp(self):
        self.exporter = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.PdfReportExporter"
        ).start()
        self.addCleanup(mock.patch.stopall)

    def test_creates_preview_pdf_at_destination(self):
        create_previews_pdf("scenario.sqlite", overwrite=True)

        call = self.exporter.export.call_args
        self.assertEqual(call.args[1], "scenario_previews.pdf")
        self.assertEqual(call.kwargs["title"], "ConFlowGen Previews")
        self.assertEqual(call.kwargs["scenario_name"], "scenario")
        self.assertTrue(call.kwargs["overwrite"])

    def test_adds_suffix_to_custom_destination(self):
        create_previews_pdf("reports/custom")

        call = self.exporter.export.call_args
        self.assertEqual(call.args[1], "reports/custom_previews.pdf")
        self.assertFalse(call.kwargs["overwrite"])
