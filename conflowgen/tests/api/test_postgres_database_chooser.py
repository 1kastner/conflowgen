import unittest
from unittest.mock import MagicMock, patch

from conflowgen import DatabaseChooser, PostgresConnectionConfig
from conflowgen.api.database_chooser import NoCurrentConnectionException


class TestPostgresDatabaseChooser(unittest.TestCase):
    def setUp(self):
        self.chooser = DatabaseChooser(
            database=DatabaseChooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=PostgresConnectionConfig(database="conflowgen_testing"),
        )
        self.chooser.postgres_database_connection = MagicMock()
        self.mock_db = MagicMock()
        self.chooser.postgres_database_connection.choose_database.return_value = (
            self.mock_db
        )

    def test_list_all_postgresql_databases(self):
        self.chooser.postgres_database_connection.list_all_postgresql_databases.return_value = [
            "first_scenario",
            "second_scenario",
        ]

        self.assertEqual(
            self.chooser.list_all_postgresql_databases(),
            ["first_scenario", "second_scenario"],
        )

    @patch("conflowgen.api.database_chooser.DataSummariesCache.reset_cache")
    def test_load_existing_postgresql_database(self, mock_reset_cache):
        self.chooser.load_existing_postgresql_database("scenario")

        self.chooser.postgres_database_connection.choose_database.assert_called_once_with(
            "scenario", create=False, reset=False
        )
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)
        mock_reset_cache.assert_called_once_with()

    def test_load_existing_postgresql_database_closes_previous_connection(self):
        self.chooser.peewee_postgres_db = MagicMock()

        self.chooser.load_existing_postgresql_database("scenario")

        self.chooser.postgres_database_connection.close_database.assert_called_once_with()
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_create_new_postgresql_database_forwards_options(self):
        self.chooser.create_new_postgresql_database(
            "scenario", overwrite=True, assume_tas=True
        )

        self.chooser.postgres_database_connection.choose_database.assert_called_once_with(
            "scenario", create=True, reset=True, assume_tas=True
        )
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_create_new_postgresql_database_closes_previous_connection(self):
        self.chooser.peewee_postgres_db = MagicMock()

        self.chooser.create_new_postgresql_database("scenario")

        self.chooser.postgres_database_connection.close_database.assert_called_once_with()
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_delete_active_postgresql_database(self):
        self.chooser.peewee_postgres_db = self.mock_db
        self.chooser.postgres_database_connection.active_scenario_name = "scenario"

        self.chooser.delete_postgresql_database("scenario")

        self.chooser.postgres_database_connection.close_database.assert_called_once_with()
        self.chooser.postgres_database_connection.delete_database.assert_called_once_with(
            "scenario"
        )
        self.assertIsNone(self.chooser.peewee_postgres_db)

    def test_delete_inactive_postgresql_database_keeps_active_connection(self):
        self.chooser.peewee_postgres_db = self.mock_db
        self.chooser.postgres_database_connection.active_scenario_name = "active_scenario"

        self.chooser.delete_postgresql_database("other_scenario")

        self.chooser.postgres_database_connection.close_database.assert_not_called()
        self.chooser.postgres_database_connection.delete_database.assert_called_once_with(
            "other_scenario"
        )
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_delete_postgresql_database_without_active_connection(self):
        self.chooser.delete_postgresql_database("scenario")

        self.chooser.postgres_database_connection.close_database.assert_not_called()
        self.chooser.postgres_database_connection.delete_database.assert_called_once_with(
            "scenario"
        )

    @patch("conflowgen.api.database_chooser.DataSummariesCache.reset_cache")
    def test_close_current_connection(self, mock_reset_cache):
        self.chooser.peewee_postgres_db = self.mock_db

        self.chooser.close_current_connection()

        self.chooser.postgres_database_connection.close_database.assert_called_once_with()
        self.assertIsNone(self.chooser.peewee_postgres_db)
        mock_reset_cache.assert_called_once_with()

    def test_close_current_connection_without_connection(self):
        with self.assertRaises(NoCurrentConnectionException):
            self.chooser.close_current_connection()

    def test_close_current_connection_requires_postgresql_connection(self):
        self.chooser.postgres_database_connection = None

        with self.assertRaisesRegex(RuntimeError, "No PostgreSQL database connection"):
            self.chooser.close_current_connection()

    def test_sqlite_methods_blocked_during_postgresql_connection(self):
        calls = (
            (self.chooser.list_all_sqlite_databases, ()),
            (self.chooser.load_existing_sqlite_database, ("scenario.sqlite",)),
            (self.chooser.create_new_sqlite_database, ("scenario.sqlite",)),
        )

        for method, args in calls:
            with self.subTest(method=method.__name__):
                with self.assertRaisesRegex(RuntimeError, "No SQLite database connection"):
                    method(*args)
