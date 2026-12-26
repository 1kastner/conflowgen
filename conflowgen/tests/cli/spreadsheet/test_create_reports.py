import io
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from conflowgen.cli.spreadsheet.create_reports import create_reports


class TestCreateReports(unittest.TestCase):
    def setUp(self):
        self.is_file = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.os.path.isfile",
            return_value=True,
        ).start()
        self.database_chooser = mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.DatabaseChooser"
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

        self.database_chooser.return_value.load_existing_sqlite_database.assert_called_once_with(
            "scenario.sqlite"
        )
        self.create_previews.assert_called_once_with(
            "scenario", overwrite=True
        )
        self.create_analyses.assert_called_once_with(
            "scenario", overwrite=True
        )

    def test_creates_only_requested_preview_report(self):
        create_reports("scenario.sqlite", report="previews")

        self.create_previews.assert_called_once_with(
            "scenario", overwrite=False
        )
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
        self.is_file.return_value = False
        output = io.StringIO()

        with redirect_stdout(output):
            create_reports("missing.sqlite")

        self.database_chooser.assert_not_called()
        self.create_previews.assert_not_called()
        self.create_analyses.assert_not_called()
        self.assertIn("does not exist", output.getvalue())

    def test_unknown_report_selection_is_rejected(self):
        with self.assertRaises(ValueError):
            create_reports("scenario.sqlite", report="unknown")

    def test_postgresql_schema_url_selects_schema_and_scenario(self):
        url = "postgresql://user:password@localhost/conflowgen#scenario"
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.PostgresConnectionConfig"
        ) as config:
            create_reports(url, overwrite=True)

        config.from_url.assert_called_once_with(url, isolation_mode="schema")
        self.database_chooser.assert_called_once_with(
            database=self.database_chooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=config.from_url.return_value,
        )
        self.database_chooser.return_value.load_existing_postgresql_database.assert_called_once_with(
            "scenario"
        )
        output_base = os.path.join(os.curdir, "scenario")
        self.create_previews.assert_called_once_with(
            output_base, overwrite=True
        )
        self.create_analyses.assert_called_once_with(
            output_base, overwrite=True
        )

    def test_postgresql_database_url_selects_database_isolation(self):
        url = "postgres://localhost/scenario_database"
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_reports.PostgresConnectionConfig"
        ) as config:
            create_reports(url, report="analyses")

        config.from_url.assert_called_once_with(url, isolation_mode="database")
        self.database_chooser.return_value.load_existing_postgresql_database.assert_called_once_with(
            "scenario_database"
        )
        self.create_previews.assert_not_called()
        self.create_analyses.assert_called_once_with(
            os.path.join(os.curdir, "scenario_database"), overwrite=False
        )

    def test_postgresql_url_requires_database_name(self):
        with self.assertRaises(ValueError):
            create_reports("postgresql://localhost")

        self.database_chooser.assert_not_called()
