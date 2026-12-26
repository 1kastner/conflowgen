import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from conflowgen.cli.spreadsheet.create_reports import create_reports
from conflowgen.cli.spreadsheet.database_connector import ConnectedDatabase


class TestCreateReports(unittest.TestCase):
    def setUp(self):
        self.connected_database = ConnectedDatabase(
            mock.MagicMock(), "scenario", "scenario"
        )
        self.connect = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.connect_to_existing_database",
            return_value=self.connected_database,
        ).start()
        self.container = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.Container"
        ).start()
        self.container.select.return_value.count.return_value = 1
        self.create_previews = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.create_previews_pdf"
        ).start()
        self.create_analyses = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.create_analyses_pdf"
        ).start()
        self.addCleanup(mock.patch.stopall)

    def test_creates_both_reports_from_existing_database(self):
        create_reports("scenario.sqlite", overwrite=True)

        self.connect.assert_called_once_with("scenario.sqlite")
        self.create_previews.assert_called_once_with("scenario", overwrite=True)
        self.create_analyses.assert_called_once_with("scenario", overwrite=True)

    def test_creates_only_requested_preview_report(self):
        create_reports("scenario.sqlite", report="previews")

        self.create_previews.assert_called_once_with("scenario", overwrite=False)
        self.create_analyses.assert_not_called()
        self.container.select.assert_not_called()

    def test_missing_generated_flow_is_explained(self):
        self.container.select.return_value.count.return_value = 0
        output = io.StringIO()

        with redirect_stdout(output):
            create_reports("scenario.sqlite", report="analyses")

        self.create_analyses.assert_not_called()
        self.assertIn("No generated container flow found", output.getvalue())

    def test_missing_database_does_not_create_reports(self):
        self.connect.side_effect = FileNotFoundError("The file missing.sqlite does not exist!")
        output = io.StringIO()

        with redirect_stdout(output):
            create_reports("missing.sqlite")

        self.create_previews.assert_not_called()
        self.create_analyses.assert_not_called()
        self.assertIn("does not exist", output.getvalue())

    def test_unknown_report_selection_is_rejected(self):
        with self.assertRaises(ValueError):
            create_reports("scenario.sqlite", report="unknown")
        self.connect.assert_not_called()
