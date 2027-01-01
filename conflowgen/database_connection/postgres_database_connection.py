from __future__ import annotations

import dataclasses
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

import peewee
from peewee import PostgresqlDatabase

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.repositories.random_seed_store_repository import (
    get_initialised_random_object,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.create_tables import (
    ALL_MODELS,
    create_tables,
    ensure_table_modification_tracking,
    set_models_schema,
)
from conflowgen.database_connection.random_order import set_random_order_seed
from conflowgen.database_connection.table_modification_tracking import (
    POSTGRES_TRACKING_FUNCTION,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.vehicle import Barge, DeepSeaVessel, Feeder, Train, Truck
from conflowgen.metadata import __version__

SCHEMA_ISOLATION = "schema"
DATABASE_ISOLATION = "database"
PUBLIC_SCHEMA = "public"
_VALID_IDENTIFIER_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


class PostgresDatabaseAlreadyExistsException(Exception):
    """Raised when a scenario database or schema already exists and overwrite was not requested."""


class PostgresDatabaseIsMissingException(Exception):
    """Raised when a requested PostgreSQL database or schema does not exist or is not initialized."""


class InvalidPostgresIdentifierException(ValueError):
    """Raised when a scenario name is not a safe PostgreSQL identifier."""


class PostgresDriverNotInstalledException(Exception):
    """Raised when the PostgreSQL driver dependency is missing."""


def validate_postgres_identifier(name: str) -> str:
    """Validate a scenario/schema/database identifier before using it in quoted SQL DDL."""
    if (
        not isinstance(name, str)
        or not _VALID_IDENTIFIER_PATTERN.fullmatch(name)
        or len(name.encode("utf-8")) > 63
    ):
        raise InvalidPostgresIdentifierException(
            f"Invalid PostgreSQL identifier {name!r}. Use letters, digits, and underscores, "
            "start with a letter or underscore, and use at most 63 characters."
        )
    return name


def _quote_identifier(name: str) -> str:
    return f'"{validate_postgres_identifier(name)}"'


@dataclass
class PostgresConnectionConfig:
    """Connection and scenario-isolation settings for PostgreSQL.

    Args:
        host: PostgreSQL server host. Defaults to the PGHOST environment variable if omitted.
        port: PostgreSQL server port. Defaults to PGPORT or libpq's default (5432) if omitted.
        user: PostgreSQL user name. Defaults to PGUSER or libpq's default if omitted.
        password: PostgreSQL password. If omitted, libpq can use PGPASSWORD or a pgpass file.
            Excluded from repr to avoid leaking credentials.
        database: Target database name in schema isolation mode (defaults to PGDATABASE or "postgres").
        admin_database: Maintenance database used for CREATE/DROP DATABASE in database isolation mode.
        isolation_mode: Either "schema" (one schema per scenario in `database`) or "database"
            (one PostgreSQL database per scenario).
        database_prefix: Optional prefix filter for list_all_postgresql_databases() in database mode.
        sslmode: Optional libpq sslmode (e.g. "require", "verify-full").
        connect_timeout: Optional connection timeout in seconds.
        application_name: Optional PostgreSQL application_name reported in pg_stat_activity.
        extra_connect_kwargs: Additional keyword arguments forwarded to the psycopg2 connection.
    """

    host: str | None = None
    port: int | None = None
    user: str | None = None
    password: str | None = field(default=None, repr=False)
    database: str | None = None
    admin_database: str = "postgres"
    isolation_mode: str = SCHEMA_ISOLATION
    database_prefix: str = ""
    sslmode: str | None = None
    connect_timeout: int | None = None
    application_name: str | None = "conflowgen"
    extra_connect_kwargs: dict[str, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.isolation_mode not in (SCHEMA_ISOLATION, DATABASE_ISOLATION):
            raise ValueError(
                f"isolation_mode must be '{SCHEMA_ISOLATION}' or '{DATABASE_ISOLATION}', "
                f"got {self.isolation_mode!r}."
            )
        validate_postgres_identifier(self.admin_database)
        self.host = self.host if self.host is not None else os.environ.get("PGHOST")
        if self.port is None:
            env_port = os.environ.get("PGPORT")
            self.port = int(env_port) if env_port and env_port.isdigit() else None
        if self.port is not None and not (1 <= int(self.port) <= 65535):
            raise ValueError(f"PostgreSQL port out of range: {self.port}")
        self.user = self.user if self.user is not None else os.environ.get("PGUSER")
        self.database = (
            self.database
            if self.database is not None
            else os.environ.get("PGDATABASE") or "postgres"
        )
        if self.connect_timeout is None:
            env_timeout = os.environ.get("PGCONNECT_TIMEOUT")
            self.connect_timeout = int(env_timeout) if env_timeout and env_timeout.isdigit() else None

    @classmethod
    def from_url(
        cls, url: str, isolation_mode: str = SCHEMA_ISOLATION, admin_database: str = "postgres", **overrides: Any
    ) -> PostgresConnectionConfig:
        """Create a config from a postgresql:// or postgres:// URL.

        Query parameters such as sslmode or connect_timeout are mapped to libpq connection arguments.
        Set isolation_mode explicitly; URLs themselves do not encode scenario isolation semantics.
        """
        parsed = urlsplit(url)
        if parsed.scheme not in ("postgresql", "postgres"):
            raise ValueError(f"Expected a postgresql:// or postgres:// URL, got scheme {parsed.scheme!r}.")
        query_values = {key: values[-1] for key, values in parse_qs(parsed.query).items()}
        kwargs: dict[str, Any] = {
            "host": parsed.hostname,
            "port": parsed.port,
            "user": unquote(parsed.username) if parsed.username else None,
            "password": unquote(parsed.password) if parsed.password else None,
            "database": unquote(parsed.path[1:]) if parsed.path and parsed.path != "/" else None,
            "isolation_mode": isolation_mode,
            "admin_database": admin_database,
        }
        extra_kwargs: dict[str, Any] = {}
        for key, value in query_values.items():
            if key == "sslmode":
                kwargs["sslmode"] = value
            elif key == "connect_timeout":
                kwargs["connect_timeout"] = int(value)
            elif key == "application_name":
                kwargs["application_name"] = value
            else:
                extra_kwargs[key] = value
        kwargs["extra_connect_kwargs"] = extra_kwargs
        kwargs.update(overrides)
        return cls(**kwargs)

    def make_connect_kwargs(self, search_path_schema: str | None = None) -> dict[str, Any]:
        """Build libpq keyword arguments without mutating the config."""
        kwargs: dict[str, Any] = dict(self.extra_connect_kwargs)
        for key in ("host", "port", "user", "password", "sslmode", "connect_timeout", "application_name"):
            value = getattr(self, key)
            if value is not None:
                kwargs[key] = value

        schema_for_search_path = search_path_schema or PUBLIC_SCHEMA
        if schema_for_search_path == PUBLIC_SCHEMA:
            search_option = "-c search_path=public"
        else:
            validate_postgres_identifier(schema_for_search_path)
            search_option = f'-c search_path="{schema_for_search_path}",public'
        base_options = str(kwargs.pop("options", "") or "")
        kwargs["options"] = f"{base_options} {search_option}".strip() if base_options else search_option
        return kwargs


def _build_postgres_driver_connection(database_name: str, connect_kwargs: dict[str, Any]) -> PostgresqlDatabase:
    return PostgresqlDatabase(
        database_name,
        field_types={"FLOAT": "DOUBLE PRECISION"},
        **connect_kwargs,
    )


def _connect_database(db: PostgresqlDatabase) -> None:
    try:
        db.connect()
    except peewee.ImproperlyConfigured as exc:
        raise PostgresDriverNotInstalledException(
            "The PostgreSQL driver is not installed. Install it with "
            "`pip install conflowgen[postgres]` or `pip install psycopg2-binary`."
        ) from exc


class PostgresDatabaseConnection:
    """Opens, creates, resets, lists, and closes PostgreSQL-backed ConFlowGen scenarios.

    Like SqliteDatabaseConnection, this class is stateful and binds ConFlowGen's global model proxy to the
    most recently chosen database or schema. Use one active scenario per Python process at a time.
    """

    def __init__(self, config: PostgresConnectionConfig | str | None = None, **kwargs: Any):
        self.logger = logging.getLogger("conflowgen")
        if isinstance(config, str):
            config_obj = PostgresConnectionConfig.from_url(config, **kwargs)
        elif config is None:
            config_obj = PostgresConnectionConfig(**kwargs)
        elif kwargs:
            config_obj = dataclasses.replace(config, **kwargs)
        else:
            config_obj = config
        self.config = config_obj
        self.database: PostgresqlDatabase | None = None
        self.active_scenario_name: str | None = None
        self.active_pg_database: str | None = None
        self.active_schema: str | None = None
        self.path_to_postgresql_database = ""

    @property
    def peewee_postgres_db(self) -> PostgresqlDatabase | None:
        return self.database

    @property
    def target_database_name(self) -> str:
        return self.config.database or "postgres"

    def _make_database(self, database_name: str, search_path_schema: str | None = None) -> PostgresqlDatabase:
        return _build_postgres_driver_connection(
            database_name, self.config.make_connect_kwargs(search_path_schema=search_path_schema)
        )

    def _open_standalone_database(self, database_name: str, search_path_schema: str | None = None) -> PostgresqlDatabase:
        db = self._make_database(database_name, search_path_schema=search_path_schema)
        _connect_database(db)
        return db

    @staticmethod
    def _fetch_all(db: peewee.Database, sql: str, params: tuple[Any, ...] = ()) -> list[Any]:
        cursor = db.execute_sql(sql, params)
        try:
            return list(cursor.fetchall())
        finally:
            cursor.close()

    @staticmethod
    def _fetch_scalar(db: peewee.Database, sql: str, params: tuple[Any, ...] = ()) -> Any:
        rows = PostgresDatabaseConnection._fetch_all(db, sql, params)
        return rows[0][0] if rows else None

    def _schema_exists(self, db: peewee.Database, schema_name: str) -> bool:
        return bool(self._fetch_scalar(db, "SELECT 1 FROM pg_namespace WHERE nspname = %s", (schema_name,)))

    def _conflowgen_tables_exist(self, db: peewee.Database, schema_name: str) -> bool:
        return bool(
            self._fetch_scalar(
                db,
                "SELECT 1 FROM pg_tables WHERE schemaname = %s AND tablename = 'randomseedstore'",
                (schema_name,),
            )
        )

    def _database_exists(self, db: peewee.Database, database_name: str) -> bool:
        return bool(self._fetch_scalar(db, "SELECT 1 FROM pg_database WHERE datname = %s", (database_name,)))

    def _drop_conflowgen_tables_in_schema(self, db: peewee.Database, schema_name: str) -> None:
        quoted_schema = _quote_identifier(schema_name)
        # pylint: disable=protected-access,no-member
        table_list = ", ".join(
            f"{quoted_schema}.{_quote_identifier(model._meta.table_name)}" for model in ALL_MODELS
        )
        db.execute_sql(f"DROP TABLE IF EXISTS {table_list} CASCADE")
        db.execute_sql(f"DROP FUNCTION IF EXISTS {quoted_schema}.{_quote_identifier(POSTGRES_TRACKING_FUNCTION)}()")

    def _drop_schema_contents(self, db: peewee.Database, schema_name: str) -> None:
        if schema_name == PUBLIC_SCHEMA:
            self._drop_conflowgen_tables_in_schema(db, schema_name)
        else:
            db.execute_sql(f"DROP SCHEMA IF EXISTS {_quote_identifier(schema_name)} CASCADE")

    @staticmethod
    def _terminate_other_backends(db: peewee.Database, database_name: str) -> None:
        db.execute_sql(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = %s AND pid <> pg_backend_pid()",
            (database_name,),
        )

    def _close_failed_target(self, target_db: PostgresqlDatabase) -> None:
        try:
            if not target_db.is_closed():
                target_db.close()
        finally:
            if database_proxy.obj is target_db:
                database_proxy.initialize(None)
            set_models_schema(None)
            self.active_scenario_name = None
            self.active_pg_database = None
            self.active_schema = None
            self.path_to_postgresql_database = ""
            if self.database is target_db:
                self.database = None
            DataSummariesCache.reset_cache()

    def choose_database(
        self, database_name: str, create: bool = False, reset: bool = False, **seeder_options: Any
    ) -> PostgresqlDatabase:
        """Choose, and optionally create or reset, a PostgreSQL-backed scenario.

        Args:
            database_name: Scenario identifier (schema name in schema mode, database name in database mode).
            create: Whether the scenario is expected to be created. If False, an existing scenario is loaded.
            reset: Only with create=True: drop and recreate an existing scenario (the overwrite flag).
            **seeder_options: Passed to seed_all_distributions on fresh scenarios (e.g. assume_tas).

        Returns:
            The connected Peewee PostgresqlDatabase instance, now bound to ConFlowGen models.
        """
        validate_postgres_identifier(database_name)
        if self.database is not None:
            self.close_database()

        if self.config.isolation_mode == DATABASE_ISOLATION:
            target_db = self._choose_database_mode(database_name, create, reset, **seeder_options)
        else:
            target_db = self._choose_schema_mode(database_name, create, reset, **seeder_options)

        self.database = target_db
        self._warn_if_version_mismatch()
        self.active_scenario_name = database_name
        self.path_to_postgresql_database = (
            f"postgresql://{self.config.host or 'localhost'}/{self.active_pg_database}"
        )
        if self.config.isolation_mode == SCHEMA_ISOLATION:
            self.path_to_postgresql_database += f"#{database_name}"
        DataSummariesCache.reset_cache()

        self.logger.debug("Opened PostgreSQL connection at %s", self.path_to_postgresql_database)
        for vehicle in (DeepSeaVessel, Feeder, Barge, Train, Truck, Container):
            self.logger.debug("Number entries in table '%s': %s", vehicle.__name__, vehicle.select().count())
        return target_db

    def _choose_schema_mode(
        self, scenario_name: str, create: bool, reset: bool, **seeder_options: Any
    ) -> PostgresqlDatabase:
        target_pg_db = self.target_database_name
        probe_db = self._open_standalone_database(target_pg_db, search_path_schema=scenario_name)
        try:
            schema_existed = self._schema_exists(probe_db, scenario_name)
        finally:
            probe_db.close()

        if create and schema_existed and not reset:
            raise PostgresDatabaseAlreadyExistsException(
                f"PostgreSQL schema '{scenario_name}' already exists in database '{target_pg_db}'. "
                "Set overwrite=True to replace it."
            )
        if not create and not schema_existed:
            raise PostgresDatabaseIsMissingException(
                f"PostgreSQL schema '{scenario_name}' does not exist in database '{target_pg_db}'."
            )

        model_schema = None if scenario_name == PUBLIC_SCHEMA else scenario_name
        set_models_schema(model_schema)
        target_db = self._make_database(target_pg_db, search_path_schema=scenario_name)
        database_proxy.initialize(target_db)
        try:
            _connect_database(target_db)
            self.active_pg_database = target_pg_db
            self.active_schema = PUBLIC_SCHEMA if scenario_name == PUBLIC_SCHEMA else scenario_name
            if create:
                with target_db.atomic():
                    if schema_existed and reset:
                        self._drop_schema_contents(target_db, scenario_name)
                    if not schema_existed or reset:
                        if scenario_name != PUBLIC_SCHEMA:
                            target_db.execute_sql(f"CREATE SCHEMA {_quote_identifier(scenario_name)}")
                    create_tables(target_db)
                    seed_all_distributions(**seeder_options)
            elif not self._conflowgen_tables_exist(target_db, scenario_name):
                raise PostgresDatabaseIsMissingException(
                    f"PostgreSQL schema '{scenario_name}' exists in database '{target_pg_db}' "
                    "but does not contain ConFlowGen tables."
                )

            if not create:
                ensure_table_modification_tracking(target_db)
            self._initialise_random_order(target_db)
        except Exception:
            self._close_failed_target(target_db)
            raise
        return target_db

    def _choose_database_mode(
        self, database_name: str, create: bool, reset: bool, **seeder_options: Any
    ) -> PostgresqlDatabase:
        admin_db = self._open_standalone_database(self.config.admin_database)
        try:
            db_existed = self._database_exists(admin_db, database_name)
            if create and db_existed and not reset:
                raise PostgresDatabaseAlreadyExistsException(
                    f"PostgreSQL database '{database_name}' already exists. Set overwrite=True to replace it."
                )
            if not create and not db_existed:
                raise PostgresDatabaseIsMissingException(f"PostgreSQL database '{database_name}' does not exist.")
            if create and db_existed and reset:
                self._terminate_other_backends(admin_db, database_name)
                admin_db.execute_sql(f"DROP DATABASE {_quote_identifier(database_name)}")
            if create and (not db_existed or reset):
                admin_db.execute_sql(f"CREATE DATABASE {_quote_identifier(database_name)}")
        finally:
            admin_db.close()

        set_models_schema(None)
        target_db = self._make_database(database_name, search_path_schema=PUBLIC_SCHEMA)
        database_proxy.initialize(target_db)
        try:
            _connect_database(target_db)
            self.active_pg_database = database_name
            self.active_schema = PUBLIC_SCHEMA
            if create:
                with target_db.atomic():
                    create_tables(target_db)
                    seed_all_distributions(**seeder_options)
            elif not self._conflowgen_tables_exist(target_db, PUBLIC_SCHEMA):
                raise PostgresDatabaseIsMissingException(
                    f"PostgreSQL database '{database_name}' exists but does not contain ConFlowGen tables. "
                    "Please check whether schema isolation was used to create the scenario, "
                    "and use a schema URL (using #schema at the end) instead of a database URL."
                )
            if not create:
                ensure_table_modification_tracking(target_db)
            self._initialise_random_order(target_db)
        except Exception:
            self._close_failed_target(target_db)
            raise
        return target_db

    def _warn_if_version_mismatch(self) -> None:
        properties = ContainerFlowGenerationProperties.get_or_none()
        if properties is not None and properties.conflowgen_version != __version__:
            self.logger.warning(
                "The PostgreSQL database was created with ConFlowGen version %s, "
                "but the current version is %s. Consider recreating the database.",
                properties.conflowgen_version,
                __version__,
            )

    @staticmethod
    def _initialise_random_order(target_db: PostgresqlDatabase) -> None:
        random_bits = get_initialised_random_object(PostgresDatabaseConnection.__name__).getrandbits(100)
        set_random_order_seed(target_db, random_bits)

    def list_all_postgresql_databases(self) -> list[str]:
        """List ConFlowGen schemas (schema mode) or non-system databases (database mode)."""
        if self.config.isolation_mode == DATABASE_ISOLATION:
            db = self._open_standalone_database(self.config.admin_database)
            try:
                rows = self._fetch_all(
                    db,
                    "SELECT datname FROM pg_database WHERE datistemplate = false AND datallowconn = true ORDER BY datname",
                )
            finally:
                db.close()
            names = [
                row[0]
                for row in rows
                if row[0] not in ("postgres", self.config.admin_database)
            ]
        else:
            db = self._open_standalone_database(self.target_database_name, search_path_schema=PUBLIC_SCHEMA)
            try:
                rows = self._fetch_all(
                    db,
                    "SELECT DISTINCT schemaname FROM pg_tables "
                    "WHERE tablename = 'randomseedstore' AND schemaname NOT LIKE 'pg_%%' "
                    "AND schemaname <> 'information_schema' ORDER BY schemaname",
                )
            finally:
                db.close()
            names = [row[0] for row in rows]

        if self.config.database_prefix:
            names = [name for name in names if name.startswith(self.config.database_prefix)]
        return sorted(names)

    def delete_database(self, database_name: str) -> None:
        """Delete an existing scenario database or schema (terminating active connections to it first)."""
        validate_postgres_identifier(database_name)
        if self.active_scenario_name == database_name and self.database is not None:
            self.close_database()

        if self.config.isolation_mode == DATABASE_ISOLATION:
            admin_db = self._open_standalone_database(self.config.admin_database)
            try:
                if not self._database_exists(admin_db, database_name):
                    raise PostgresDatabaseIsMissingException(f"PostgreSQL database '{database_name}' does not exist.")
                self._terminate_other_backends(admin_db, database_name)
                admin_db.execute_sql(f"DROP DATABASE {_quote_identifier(database_name)}")
            finally:
                admin_db.close()
        else:
            target_db = self._open_standalone_database(self.target_database_name, search_path_schema=PUBLIC_SCHEMA)
            try:
                if not self._schema_exists(target_db, database_name):
                    raise PostgresDatabaseIsMissingException(
                        f"PostgreSQL schema '{database_name}' does not exist in database '{self.target_database_name}'."
                    )
                with target_db.atomic():
                    self._drop_schema_contents(target_db, database_name)
            finally:
                target_db.close()

        set_models_schema(None)
        DataSummariesCache.reset_cache()

    def close_database(self) -> None:
        """Close the active connection owned by this object and release global model schema state."""
        if self.database is None:
            raise RuntimeError(
                "You must first create a connection to a PostgreSQL database or schema before closing it."
            )
        current = self.database
        self.database = None
        if not current.is_closed():
            current.close()
        if database_proxy.obj is current:
            database_proxy.initialize(None)
        set_models_schema(None)
        self.active_scenario_name = None
        self.active_pg_database = None
        self.active_schema = None
        self.path_to_postgresql_database = ""
        DataSummariesCache.reset_cache()
