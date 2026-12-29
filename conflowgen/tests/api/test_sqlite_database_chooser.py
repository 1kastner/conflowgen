import unittest
from unittest.mock import MagicMock, patch

from conflowgen.api.database_chooser import (
    DatabaseChooser,
    NoCurrentConnectionException,
)
from conflowgen.domain_models.base_model import database_proxy


class TestSqliteDatabaseChooser(unittest.TestCase):
    def setUp(self):
        self.chooser = DatabaseChooser()
        self.chooser.sqlite_database_connection = MagicMock()
        self.mock_db = MagicMock()
        self.chooser.sqlite_database_connection.choose_database.return_value = (
            self.mock_db
        )

    def test_list_all_sqlite_databases(self):
        self.chooser.sqlite_database_connection.list_all_sqlite_databases.return_value = [
            "first.sqlite",
            "second.sqlite",
        ]

        self.assertEqual(
            self.chooser.list_all_sqlite_databases(),
            ["first.sqlite", "second.sqlite"],
        )

    @patch("conflowgen.api.database_chooser.DataSummariesCache.reset_cache")
    def test_load_existing_sqlite_database(self, mock_reset_cache):
        self.chooser.load_existing_sqlite_database("scenario.sqlite")

        self.chooser.sqlite_database_connection.choose_database.assert_called_once_with(
            "scenario.sqlite", create=False, reset=False
        )
        self.assertEqual(self.chooser.peewee_sqlite_db, self.mock_db)
        mock_reset_cache.assert_called_once_with()

    def test_load_existing_sqlite_database_closes_previous_connection(self):
        previous_db = MagicMock()
        self.chooser.peewee_sqlite_db = previous_db

        self.chooser.load_existing_sqlite_database("scenario.sqlite")

        previous_db.close.assert_called_once_with()
        self.assertEqual(self.chooser.peewee_sqlite_db, self.mock_db)

    def test_create_new_sqlite_database_forwards_options(self):
        self.chooser.create_new_sqlite_database(
            "scenario.sqlite", overwrite=True, assume_tas=True
        )

        self.chooser.sqlite_database_connection.choose_database.assert_called_once_with(
            "scenario.sqlite", create=True, reset=True, assume_tas=True
        )
        self.assertEqual(self.chooser.peewee_sqlite_db, self.mock_db)

    def test_create_new_sqlite_database_closes_previous_connection(self):
        previous_db = MagicMock()
        self.chooser.peewee_sqlite_db = previous_db

        self.chooser.create_new_sqlite_database("scenario.sqlite")

        previous_db.close.assert_called_once_with()
        self.assertEqual(self.chooser.peewee_sqlite_db, self.mock_db)

    @patch("conflowgen.api.database_chooser.DataSummariesCache.reset_cache")
    def test_close_current_connection(self, mock_reset_cache):
        self.chooser.peewee_sqlite_db = self.mock_db

        self.chooser.close_current_connection()

        self.mock_db.close.assert_called_once_with()
        self.assertIsNone(self.chooser.peewee_sqlite_db)
        mock_reset_cache.assert_called_once_with()

    def test_close_current_connection_resets_global_model_state(self):
        mock_db = MagicMock()
        self.chooser.sqlite_database_connection.sqlite_db_connection = None
        self.chooser.peewee_sqlite_db = mock_db
        database_proxy.initialize(mock_db)

        self.chooser.close_current_connection()

        mock_db.close.assert_called_once_with()
        self.assertIsNone(database_proxy.obj)
        self.assertIsNone(self.chooser.sqlite_database_connection.sqlite_db_connection)
        self.assertEqual(self.chooser.sqlite_database_connection.path_to_sqlite_database, "")

    def test_close_current_connection_without_connection(self):
        with self.assertRaises(NoCurrentConnectionException):
            self.chooser.close_current_connection()

    def test_close_current_connection_requires_sqlite_helper(self):
        self.chooser.sqlite_database_connection = None

        with self.assertRaisesRegex(RuntimeError, "No SQLite database connection"):
            self.chooser.close_current_connection()

    def test_sqlite_methods_require_sqlite_helper(self):
        self.chooser.sqlite_database_connection = None
        calls = (
            (self.chooser.list_all_sqlite_databases, ()),
            (self.chooser.load_existing_sqlite_database, ("scenario.sqlite",)),
            (self.chooser.create_new_sqlite_database, ("scenario.sqlite",)),
        )

        for method, args in calls:
            with self.subTest(method=method.__name__):
                with self.assertRaisesRegex(RuntimeError, "No SQLite database connection"):
                    method(*args)

    def test_postgresql_methods_require_postgresql_helper(self):
        calls = (
            (self.chooser.list_all_postgresql_databases, ()),
            (self.chooser.load_existing_postgresql_database, ("scenario",)),
            (self.chooser.create_new_postgresql_database, ("scenario",)),
            (self.chooser.delete_postgresql_database, ("scenario",)),
        )

        for method, args in calls:
            with self.subTest(method=method.__name__):
                with self.assertRaisesRegex(RuntimeError, "No PostgreSQL database connection"):
                    method(*args)
