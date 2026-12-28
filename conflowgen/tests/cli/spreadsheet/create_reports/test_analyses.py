import unittest
from unittest import mock

from conflowgen.cli.spreadsheet.create_reports import create_analyses_pdf


class TestCreateAnalysesPdf(unittest.TestCase):
    def setUp(self):
        self.exporter = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.PdfReportExporter"
        ).start()
        self.addCleanup(mock.patch.stopall)

    def test_creates_analysis_pdf_at_destination(self):
        create_analyses_pdf("scenario.sqlite", overwrite=True)

        call = self.exporter.export.call_args
        self.assertEqual(call.args[1], "scenario_analyses.pdf")
        self.assertEqual(call.kwargs["title"], "ConFlowGen Analyses")
        self.assertEqual(call.kwargs["scenario_name"], "scenario")
        self.assertTrue(call.kwargs["overwrite"])
