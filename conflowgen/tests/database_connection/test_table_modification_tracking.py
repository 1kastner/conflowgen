from __future__ import annotations

import datetime
import os
import tempfile
import unittest
import uuid
from unittest.mock import patch

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.application.models.table_modification import TableModification
from conflowgen.database_connection.create_tables import (
    INPUT_TABLE_NAMES,
    create_tables,
)
from conflowgen.database_connection.postgres_database_connection import (
    DATABASE_ISOLATION,
    PostgresConnectionConfig,
    PostgresDatabaseConnection,
)
from conflowgen.database_connection.sqlite_database_connection import (
    SqliteDatabaseConnection,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.empty_container_weight import (
    EmptyContainerWeight,
)
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db

LENGTH_TABLE = ContainerLengthDistribution._meta.table_name  # pylint: disable=protected-access,no-member
EMPTY_WEIGHT_TABLE = EmptyContainerWeight._meta.table_name  # pylint: disable=protected-access,no-member


def _create_container():
    Container.create(
        weight=20,
        length=ContainerLength.twenty_feet,
        storage_requirement=StorageRequirement.standard,
        delivered_by=ModeOfTransport.feeder,
        picked_up_by=ModeOfTransport.truck,
        picked_up_by_initial=ModeOfTransport.truck,
    )


def _generate_with_mocked_pipeline(manager, during_generation=None):
    service = manager.container_flow_generation_service

    def generate():
        service.clear_previous_container_flow()
        _create_container()
        if during_generation is not None:
            during_generation()

    with (
        patch.object(service, "_reseed_random_number_generators"),
        patch.object(service, "_generate_container_flow", side_effect=generate),
    ):
        manager.generate()


def _exercise_tracking(test_case, database):
    """Exercise the identical freshness contract against either database engine."""
    manager = ContainerFlowGenerationManager()
    test_case.assertFalse(manager.container_flow_data_is_up_to_date())
    test_case.assertEqual(manager.get_modified_input_tables(), sorted(INPUT_TABLE_NAMES))
    test_case.assertIsNone(manager.get_last_successful_generation())
    test_case.assertIsInstance(manager.get_input_table_last_modified()[LENGTH_TABLE], datetime.datetime)

    _generate_with_mocked_pipeline(manager)
    test_case.assertTrue(manager.container_flow_data_is_up_to_date())
    test_case.assertEqual(manager.get_modified_input_tables(), [])
    test_case.assertIsNotNone(manager.get_last_successful_generation())

    before = TableModification.get_by_id(LENGTH_TABLE)
    row = ContainerLengthDistribution.get()
    with test_case.assertRaises(RuntimeError), database.atomic():
        ContainerLengthDistribution.update(fraction=0.1).execute()
        test_case.assertFalse(manager.container_flow_data_is_up_to_date())
        raise RuntimeError("Roll back the input change")
    test_case.assertEqual(TableModification.get_by_id(LENGTH_TABLE).revision, before.revision)
    test_case.assertEqual(TableModification.get_by_id(LENGTH_TABLE).last_modified, before.last_modified)
    test_case.assertTrue(manager.container_flow_data_is_up_to_date())

    row.delete_instance()
    test_case.assertFalse(manager.container_flow_data_is_up_to_date())
    test_case.assertEqual(manager.get_modified_input_tables(), [LENGTH_TABLE])
    after_delete = TableModification.get_by_id(LENGTH_TABLE).revision
    ContainerLengthDistribution.create(container_length=row.container_length, fraction=row.fraction)
    after_insert = TableModification.get_by_id(LENGTH_TABLE).revision
    test_case.assertGreater(after_insert, after_delete)

    # Changing input during generation must not certify those newer inputs.
    _generate_with_mocked_pipeline(
        manager, lambda: ContainerLengthDistribution.update(fraction=0.2).execute()
    )
    test_case.assertEqual(manager.get_modified_input_tables(), [LENGTH_TABLE])
    test_case.assertFalse(manager.container_flow_data_is_up_to_date())

    _generate_with_mocked_pipeline(manager)
    test_case.assertTrue(manager.container_flow_data_is_up_to_date())

    def fail():
        raise RuntimeError("Generation failed after writing partial output")

    with test_case.assertRaises(RuntimeError):
        _generate_with_mocked_pipeline(manager, fail)
    test_case.assertTrue(manager.container_flow_data_exists())
    test_case.assertFalse(manager.container_flow_data_is_up_to_date())
    test_case.assertIsNone(manager.get_last_successful_generation())


class TestSqliteTableModificationTracking(unittest.TestCase):
    def test_tracking(self):
        database = setup_sqlite_in_memory_db()
        self.addCleanup(database.close)
        create_tables(database)
        seed_all_distributions()
        _exercise_tracking(self, database)

    def test_legacy_database_and_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            connection = SqliteDatabaseConnection(directory)
            database = connection.choose_database("legacy.sqlite", create=True)
            _create_container()
            # Simulate the schema of a database created before tracking was introduced.
            for table in INPUT_TABLE_NAMES:
                for operation in ("insert", "update", "delete"):
                    database.execute_sql(f'DROP TRIGGER "conflowgen_track_{table}_{operation}"')
            TableModification.drop_table()
            connection.close_database()
            try:
                connection.choose_database("legacy.sqlite")
                manager = ContainerFlowGenerationManager()
                self.assertTrue(manager.container_flow_data_exists())
                self.assertFalse(manager.container_flow_data_is_up_to_date())
                self.assertIsNone(manager.get_input_table_last_modified()[LENGTH_TABLE])
                _generate_with_mocked_pipeline(manager)
                self.assertTrue(manager.container_flow_data_is_up_to_date())
                connection.close_database()
                connection.choose_database("legacy.sqlite")
                self.assertTrue(manager.container_flow_data_is_up_to_date())
            finally:
                if connection.sqlite_db_connection is not None:
                    connection.close_database()

    def test_legacy_database_with_missing_input_table(self):
        with tempfile.TemporaryDirectory() as directory:
            connection = SqliteDatabaseConnection(directory)
            database = connection.choose_database("legacy.sqlite", create=True)
            _create_container()
            # Prepared databases from older ConFlowGen releases may lack this input table.
            for table in INPUT_TABLE_NAMES:
                for operation in ("insert", "update", "delete"):
                    database.execute_sql(f'DROP TRIGGER "conflowgen_track_{table}_{operation}"')
            TableModification.drop_table()
            EmptyContainerWeight.drop_table()
            connection.close_database()
            try:
                database = connection.choose_database("legacy.sqlite")
                manager = ContainerFlowGenerationManager()
                self.assertTrue(manager.container_flow_data_exists())
                self.assertFalse(manager.container_flow_data_is_up_to_date())
                self.assertFalse(EmptyContainerWeight.table_exists())
                self.assertIsNone(TableModification.get_or_none(TableModification.table_name == EMPTY_WEIGHT_TABLE))

                # Existing inputs are tracked, but missing inputs cannot be certified as fresh.
                ContainerLengthDistribution.update(fraction=0.1).execute()
                self.assertGreater(TableModification.get_by_id(LENGTH_TABLE).revision, 0)
                _generate_with_mocked_pipeline(manager)
                self.assertEqual(manager.get_modified_input_tables(), [EMPTY_WEIGHT_TABLE])
                self.assertIsNone(manager.get_last_successful_generation())
                self.assertFalse(manager.container_flow_data_is_up_to_date())

                # Creating the missing input table later should install its tracking without losing existing revisions.
                length_revision = TableModification.get_by_id(LENGTH_TABLE).revision
                create_tables(database)
                EmptyContainerWeight.create(container_length=ContainerLength.twenty_feet, weight_category=3)
                self.assertEqual(TableModification.get_by_id(LENGTH_TABLE).revision, length_revision)
                self.assertGreater(TableModification.get_by_id(EMPTY_WEIGHT_TABLE).revision, 0)
                _generate_with_mocked_pipeline(manager)
                self.assertTrue(manager.container_flow_data_is_up_to_date())
            finally:
                if connection.sqlite_db_connection is not None:
                    connection.close_database()


POSTGRES_TEST_URL = os.environ.get("CONFLOWGEN_POSTGRES_TEST_URL")


@unittest.skipUnless(POSTGRES_TEST_URL, "Set CONFLOWGEN_POSTGRES_TEST_URL to run PostgreSQL integration tests")
class TestPostgresTableModificationTracking(unittest.TestCase):
    def _exercise_isolation(self, isolation_mode):
        name = f"tracking_{uuid.uuid4().hex}"
        connection = PostgresDatabaseConnection(
            PostgresConnectionConfig.from_url(POSTGRES_TEST_URL, isolation_mode=isolation_mode)
        )
        try:
            database = connection.choose_database(name, create=True)
            _exercise_tracking(self, database)
            manager = ContainerFlowGenerationManager()
            _generate_with_mocked_pipeline(manager)
            self.assertTrue(manager.container_flow_data_is_up_to_date())

            # A different search path must not redirect a schema-qualified write or its trigger.
            schema = connection.active_schema
            database.execute_sql("SET search_path TO public")
            database.execute_sql(f'TRUNCATE TABLE "{schema}"."{LENGTH_TABLE}"')
            database.execute_sql(f'SET search_path TO "{schema}", public')
            self.assertEqual(manager.get_modified_input_tables(), [LENGTH_TABLE])
            connection.close_database()
            connection.choose_database(name)
            self.assertEqual(manager.get_modified_input_tables(), [LENGTH_TABLE])

            # Opening another schema must not expose the first scenario's revision history.
            if isolation_mode == "schema":
                other_name = f"tracking_{uuid.uuid4().hex}"
                try:
                    connection.choose_database(other_name, create=True)
                    self.assertIsNone(manager.get_last_successful_generation())
                    self.assertEqual(manager.get_modified_input_tables(), sorted(INPUT_TABLE_NAMES))
                finally:
                    connection.delete_database(other_name)
                connection.choose_database(name)
                self.assertEqual(manager.get_modified_input_tables(), [LENGTH_TABLE])
        finally:
            if name in connection.list_all_postgresql_databases():
                connection.delete_database(name)

    def test_schema_isolation(self):
        self._exercise_isolation("schema")

    def test_database_isolation(self):
        self._exercise_isolation(DATABASE_ISOLATION)
