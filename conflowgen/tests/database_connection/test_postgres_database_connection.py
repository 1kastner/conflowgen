from __future__ import annotations

import os
import unittest
import uuid
from unittest.mock import MagicMock, patch

import peewee

from conflowgen.database_connection.postgres_database_connection import (
    DATABASE_ISOLATION,
    InvalidPostgresIdentifierException,
    PostgresConnectionConfig,
    PostgresDatabaseConnection,
    PostgresDriverNotInstalledException,
    _connect_database,
    validate_postgres_identifier,
)
from conflowgen.database_connection.random_order import (
    random_order,
    set_random_order_seed,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule


class TestPostgresConnectionConfig(unittest.TestCase):
    def test_from_url(self):
        config = PostgresConnectionConfig.from_url(
            "postgresql://user%20name:p%40ssword@localhost:5544/scenario_db"
            "?sslmode=require&connect_timeout=5&application_name=test&work_mem=64MB"
        )

        self.assertEqual(config.host, "localhost")
        self.assertEqual(config.port, 5544)
        self.assertEqual(config.user, "user name")
        self.assertEqual(config.password, "p@ssword")
        self.assertEqual(config.database, "scenario_db")
        self.assertEqual(config.sslmode, "require")
        self.assertEqual(config.connect_timeout, 5)
        self.assertEqual(config.application_name, "test")
        self.assertEqual(config.extra_connect_kwargs, {"work_mem": "64MB"})
        self.assertNotIn("p@ssword", repr(config))

    def test_from_url_rejects_other_schemes(self):
        with self.assertRaises(ValueError):
            PostgresConnectionConfig.from_url("sqlite://scenario_db")

    def test_connect_kwargs_include_search_path(self):
        config = PostgresConnectionConfig(
            host="localhost",
            database="scenario_db",
            extra_connect_kwargs={"options": "-c statement_timeout=1000"},
        )

        kwargs = config.make_connect_kwargs(search_path_schema="scenario_1")

        self.assertEqual(
            kwargs["options"],
            '-c statement_timeout=1000 -c search_path="scenario_1",public',
        )
        self.assertEqual(config.extra_connect_kwargs["options"], "-c statement_timeout=1000")

    def test_environment_defaults(self):
        environment = {
            "PGHOST": "database-host",
            "PGPORT": "5433",
            "PGUSER": "database-user",
            "PGDATABASE": "database-name",
            "PGCONNECT_TIMEOUT": "10",
        }
        with patch.dict(os.environ, environment, clear=True):
            config = PostgresConnectionConfig()

        self.assertEqual(config.host, "database-host")
        self.assertEqual(config.port, 5433)
        self.assertEqual(config.user, "database-user")
        self.assertEqual(config.database, "database-name")
        self.assertEqual(config.connect_timeout, 10)

    def test_invalid_isolation_mode(self):
        with self.assertRaises(ValueError):
            PostgresConnectionConfig(isolation_mode="table")

    def test_invalid_port(self):
        with self.assertRaises(ValueError):
            PostgresConnectionConfig(port=65536)


class TestPostgresIdentifiers(unittest.TestCase):
    def test_valid_identifier(self):
        self.assertEqual(validate_postgres_identifier("scenario_01"), "scenario_01")

    def test_invalid_identifiers(self):
        for identifier in ("", "1scenario", "scenario-name", "scenario;DROP", "a" * 64):
            with self.subTest(identifier=identifier), self.assertRaises(InvalidPostgresIdentifierException):
                validate_postgres_identifier(identifier)


class TestPostgresVersionWarning(unittest.TestCase):
    def test_existing_scenario_version_mismatch_logs_warning(self):
        connection = PostgresDatabaseConnection()
        properties = MagicMock(conflowgen_version="0.0.0")
        with patch(
            "conflowgen.database_connection.postgres_database_connection.ContainerFlowGenerationProperties.get_or_none",
            return_value=properties,
        ), self.assertLogs("conflowgen", level="WARNING") as logs:
            connection._warn_if_version_mismatch()

        self.assertTrue(
            any("PostgreSQL database was created with ConFlowGen version 0.0.0" in line for line in logs.output)
        )

    def test_matching_scenario_version_does_not_log_warning(self):
        from conflowgen.metadata import __version__

        connection = PostgresDatabaseConnection()
        properties = MagicMock(conflowgen_version=__version__)
        with patch(
            "conflowgen.database_connection.postgres_database_connection.ContainerFlowGenerationProperties.get_or_none",
            return_value=properties,
        ), patch.object(connection.logger, "warning") as warning:
            connection._warn_if_version_mismatch()

        warning.assert_not_called()


class TestPostgresRandomOrder(unittest.TestCase):
    def tearDown(self):
        database_proxy.initialize(None)

    def test_random_order_uses_deterministic_postgresql_expression(self):
        db = peewee.PostgresqlDatabase("scenario_db")
        database_proxy.initialize(db)
        set_random_order_seed(db, 123)

        sql, params = Schedule.select().order_by(random_order(Schedule.id)).sql()

        self.assertIn("ORDER BY md5", sql)
        self.assertEqual(params[-1], "123:")

    def test_missing_driver_has_actionable_error(self):
        db = MagicMock()
        db.connect.side_effect = peewee.ImproperlyConfigured("driver missing")

        with self.assertRaises(PostgresDriverNotInstalledException):
            _connect_database(db)


POSTGRES_TEST_URL = os.environ.get("CONFLOWGEN_POSTGRES_TEST_URL")


@unittest.skipUnless(
    POSTGRES_TEST_URL,
    "Set CONFLOWGEN_POSTGRES_TEST_URL to run PostgreSQL integration tests",
)
class TestPostgresDatabaseConnectionIntegration(unittest.TestCase):
    def setUp(self):
        self.scenario_name = f"test_{uuid.uuid4().hex}"
        self.connection: PostgresDatabaseConnection | None = None

    def tearDown(self):
        if self.connection is None:
            return
        if self.connection.database is not None:
            self.connection.close_database()
        if self.scenario_name in self.connection.list_all_postgresql_databases():
            self.connection.delete_database(self.scenario_name)

    def _make_connection(self, isolation_mode: str) -> PostgresDatabaseConnection:
        return PostgresDatabaseConnection(
            PostgresConnectionConfig.from_url(POSTGRES_TEST_URL, isolation_mode=isolation_mode)
        )

    def _exercise_lifecycle(self, isolation_mode: str):
        self.connection = self._make_connection(isolation_mode)
        self.connection.choose_database(self.scenario_name, create=True)
        self.assertGreater(ContainerLengthDistribution.select().count(), 0)
        self.assertIn(self.scenario_name, self.connection.list_all_postgresql_databases())

        self.connection.close_database()
        self.connection.choose_database(self.scenario_name)
        self.assertGreater(ContainerLengthDistribution.select().count(), 0)

        self.connection.choose_database(self.scenario_name, create=True, reset=True)
        self.assertGreater(ContainerLengthDistribution.select().count(), 0)
        self.connection.delete_database(self.scenario_name)
        self.assertNotIn(self.scenario_name, self.connection.list_all_postgresql_databases())

    def test_schema_isolation_lifecycle(self):
        self._exercise_lifecycle("schema")

    def test_database_isolation_lifecycle(self):
        self._exercise_lifecycle(DATABASE_ISOLATION)
