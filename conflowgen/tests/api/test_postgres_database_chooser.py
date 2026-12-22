import unittest
from unittest.mock import MagicMock

from conflowgen import DatabaseChooser, PostgresConnectionConfig


class TestPostgresDatabaseChooser(unittest.TestCase):
    def setUp(self):
        self.chooser = DatabaseChooser(
            postgres_connection_config=PostgresConnectionConfig(database="conflowgen")
        )
        self.chooser.postgres_database_connection = MagicMock()
        self.mock_db = MagicMock()
        self.chooser.postgres_database_connection.choose_database.return_value = self.mock_db

    def test_create_new_postgresql_database(self):
        self.chooser.create_new_postgresql_database(
            "scenario", overwrite=True, assume_tas=True
        )

        self.chooser.postgres_database_connection.choose_database.assert_called_once_with(
            "scenario", create=True, reset=True, assume_tas=True
        )
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_load_existing_postgresql_database(self):
        self.chooser.load_existing_postgresql_database("scenario")

        self.chooser.postgres_database_connection.choose_database.assert_called_once_with(
            "scenario", create=False, reset=False
        )
        self.assertEqual(self.chooser.peewee_postgres_db, self.mock_db)

    def test_list_all_postgresql_databases(self):
        self.chooser.postgres_database_connection.list_all_postgresql_databases.return_value = [
            "scenario"
        ]

        self.assertEqual(self.chooser.list_all_postgresql_databases(), ["scenario"])

    def test_close_current_connection(self):
        self.chooser.peewee_postgres_db = self.mock_db

        self.chooser.close_current_connection()

        self.chooser.postgres_database_connection.close_database.assert_called_once()
        self.assertIsNone(self.chooser.peewee_postgres_db)

    def test_delete_active_postgresql_database(self):
        self.chooser.peewee_postgres_db = self.mock_db
        self.chooser.postgres_database_connection.active_scenario_name = "scenario"

        self.chooser.delete_postgresql_database("scenario")

        self.chooser.postgres_database_connection.close_database.assert_called_once()
        self.chooser.postgres_database_connection.delete_database.assert_called_once_with(
            "scenario"
        )
        self.assertIsNone(self.chooser.peewee_postgres_db)
