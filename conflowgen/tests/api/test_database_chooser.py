import unittest
from unittest.mock import MagicMock, patch

from conflowgen.api.database_chooser import DatabaseChooser


class TestDatabaseChooserInitialization(unittest.TestCase):
    @patch("conflowgen.api.database_chooser.SqliteDatabaseConnection")
    def test_defaults_to_sqlite(self, mock_connection_class):
        chooser = DatabaseChooser()

        mock_connection_class.assert_called_once_with(sqlite_databases_directory=None)
        self.assertEqual(chooser.database, DatabaseChooser.DatabaseType.SQLITE)
        self.assertIsNone(chooser.postgres_database_connection)
        self.assertIsNone(chooser.peewee_sqlite_db)
        self.assertIsNone(chooser.peewee_postgres_db)

    @patch("conflowgen.api.database_chooser.SqliteDatabaseConnection")
    def test_forwards_sqlite_directory(self, mock_connection_class):
        DatabaseChooser(sqlite_databases_directory="custom-directory")

        mock_connection_class.assert_called_once_with(
            sqlite_databases_directory="custom-directory"
        )

    @patch("conflowgen.api.database_chooser.PostgresDatabaseConnection")
    def test_initializes_postgresql(self, mock_connection_class):
        config = MagicMock()

        chooser = DatabaseChooser(
            database=DatabaseChooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=config,
        )

        mock_connection_class.assert_called_once_with(config=config)
        self.assertEqual(chooser.database, DatabaseChooser.DatabaseType.POSTGRESQL)
        self.assertIsNone(chooser.sqlite_database_connection)
        self.assertIsNone(chooser.peewee_sqlite_db)
        self.assertIsNone(chooser.peewee_postgres_db)

    def test_rejects_unknown_database_type(self):
        with self.assertRaisesRegex(ValueError, "only supports SQLite and PostgreSQL"):
            DatabaseChooser(database="unknown")
