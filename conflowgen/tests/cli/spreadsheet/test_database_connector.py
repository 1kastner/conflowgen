import os
import tempfile
import unittest
from unittest import mock

from conflowgen.api.database_chooser import DatabaseType
from conflowgen.cli.spreadsheet.database_connector import (
    _create_new_sqlite_database,
    connect_to_existing_database,
    is_postgresql_url,
)


class TestDatabaseConnector(unittest.TestCase):
    def setUp(self):
        manager = mock.patch(
            "conflowgen.cli.spreadsheet.database_connector."
            "ContainerFlowGenerationManager"
        ).start()
        self.addCleanup(mock.patch.stopall)
        manager.return_value.get_properties.return_value = {"name": "scenario"}
        manager.return_value.container_flow_data_exists.return_value = False

    def test_identifies_postgresql_urls(self):
        self.assertTrue(is_postgresql_url("postgresql://localhost/scenario"))
        self.assertTrue(is_postgresql_url("postgres://localhost/scenario"))
        self.assertFalse(is_postgresql_url("scenario.sqlite"))

    def test_connects_to_existing_sqlite_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = os.path.join(temporary_directory, "scenario.sqlite")
            with open(source, "wb") as file:
                file.write(b"database")
            with mock.patch(
                "conflowgen.cli.spreadsheet.database_connector.DatabaseChooser"
            ) as database_chooser:
                connected = connect_to_existing_database(source)

            database_chooser.return_value.load_existing_sqlite_database.assert_called_once_with(
                os.path.abspath(source)
            )
            self.assertEqual(connected.scenario_name, "scenario")
            self.assertEqual(
                connected.output_path_without_ending,
                os.path.join(temporary_directory, "scenario"),
            )

    def test_missing_sqlite_database_is_rejected(self):
        with mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.DatabaseChooser"
        ) as database_chooser:
            with self.assertRaises(FileNotFoundError):
                connect_to_existing_database("missing.sqlite")
        database_chooser.assert_not_called()

    def test_postgresql_schema_url_selects_schema_isolation(self):
        url = "postgresql://user:password@localhost/conflowgen#scenario"
        with mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.PostgresConnectionConfig"
        ) as config, mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.DatabaseChooser"
        ) as database_chooser:
            connected = connect_to_existing_database(url)

        config.from_url.assert_called_once_with(url, isolation_mode="schema")
        database_chooser.assert_called_once_with(
            database=DatabaseType.POSTGRESQL,
            postgres_connection_config=config.from_url.return_value,
        )
        database_chooser.return_value.load_existing_postgresql_database.assert_called_once_with(
            "scenario"
        )
        self.assertEqual(connected.scenario_name, "scenario")
        self.assertEqual(
            connected.output_path_without_ending,
            os.path.join(os.curdir, "scenario"),
        )

    def test_postgresql_database_url_selects_database_isolation(self):
        url = "postgres://localhost/scenario_database"
        with mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.PostgresConnectionConfig"
        ) as config, mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.DatabaseChooser"
        ) as database_chooser:
            connected = connect_to_existing_database(url)

        config.from_url.assert_called_once_with(url, isolation_mode="database")
        database_chooser.return_value.load_existing_postgresql_database.assert_called_once_with(
            "scenario_database"
        )
        self.assertEqual(connected.scenario_name, "scenario_database")

    def test_postgresql_url_requires_database_name(self):
        with self.assertRaises(ValueError):
            connect_to_existing_database("postgresql://localhost")

    def test_creates_new_sqlite_database(self):
        with mock.patch(
            "conflowgen.cli.spreadsheet.database_connector.DatabaseChooser"
        ) as database_chooser:
            _create_new_sqlite_database("scenario.sqlite", overwrite=True)
        database_chooser.return_value.create_new_sqlite_database.assert_called_once_with(
            os.path.abspath("scenario.sqlite"), overwrite=True
        )
