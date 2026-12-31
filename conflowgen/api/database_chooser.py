from __future__ import annotations

import enum
import logging

from peewee import PostgresqlDatabase, SqliteDatabase

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.create_tables import set_models_schema
from conflowgen.database_connection.postgres_database_connection import (
    PostgresConnectionConfig,
    PostgresDatabaseConnection,
)
from conflowgen.database_connection.sqlite_database_connection import (
    SqliteDatabaseConnection,
)
from conflowgen.domain_models.base_model import database_proxy


class NoCurrentConnectionException(Exception):
    """Raised when an operation requires an active database connection but none is open."""


class DatabaseType(enum.Enum):
    """Supported database backends for :class:`DatabaseChooser`."""

    SQLITE = "sqlite"  # doc: Local SQLite databases
    POSTGRESQL = "postgresql"  # doc: PostgreSQL databases or schemas


class DatabaseChooser:
    """
    This is a stateful library. For the purpose of reproducibility, the current input distributions are all stored in
    the database, likewise the generated vehicles etc. Thus, different scenarios can be stored in different SQLite
    databases, PostgreSQL schemas, or PostgreSQL databases.
    """

    def __init__(
        self,
        database: DatabaseType = DatabaseType.SQLITE,
        *,
        sqlite_databases_directory: str | None = None,
        postgres_connection_config: PostgresConnectionConfig | str | None = None,
    ):
        """
        Args:
            database: The type of database to use. At the moment, only SQLite and PostgreSQL are supported. SQLite is the default option.
            sqlite_databases_directory: The DatabaseChooser opens one directory. All databases are saved to and load
                from this directory. It defaults to ``<project root>/data/databases/``.
            postgres_connection_config: PostgreSQL connection settings or a ``postgresql://`` URL. If omitted, the
                standard PostgreSQL environment variables are used when a PostgreSQL database is chosen.
        """
        self.database = database
        self.logger = logging.getLogger("conflowgen")
        self.sqlite_database_connection = None
        self.postgres_database_connection = None
        if not isinstance(database, DatabaseType):
            try:
                database = DatabaseType[database.lower()]
            except KeyError:
                raise ValueError(  # noqa: R59 raise-missing-from
                    f"Invalid database type: {database!r}. Please choose from {', '.join([e.value for e in list(DatabaseType)])}."
                )
        if database == DatabaseType.SQLITE:
            self.sqlite_database_connection = SqliteDatabaseConnection(
                sqlite_databases_directory=sqlite_databases_directory
            )
        elif database == DatabaseType.POSTGRESQL:
            self.postgres_database_connection = PostgresDatabaseConnection(
                config=postgres_connection_config
            )
        else:
            raise ValueError(
                "DatabaseChooser only supports SQLite and PostgreSQL databases. Please choose one of these two options."
            )
        self.peewee_sqlite_db: SqliteDatabase | None = None
        self.peewee_postgres_db: PostgresqlDatabase | None = None

    def list_all_sqlite_databases(self) -> list[str]:
        """
        Returns:
             A list of all SQLite databases in the opened directory
        """
        if self.sqlite_database_connection is None:
            raise RuntimeError("No SQLite database connection available.")
        all_sqlite_databases = (
            self.sqlite_database_connection.list_all_sqlite_databases()
        )
        return all_sqlite_databases

    def load_existing_sqlite_database(self, file_name: str) -> None:
        """
        Args:
            file_name: The file name of an SQLite database in the opened directory
        """
        if self.sqlite_database_connection is None:
            raise RuntimeError("No SQLite database connection available.")
        if self.peewee_sqlite_db is not None or self.peewee_postgres_db is not None:
            self._close_and_reset_db()
        DataSummariesCache.reset_cache()
        self.peewee_sqlite_db = self.sqlite_database_connection.choose_database(
            file_name, create=False, reset=False
        )

    def create_new_sqlite_database(
        self, file_name: str, overwrite: bool = False, **seeder_options
    ) -> None:
        """
        All required tables are created and all input distributions are seeded with default values. These can be simply
        overwritten by the use-case specific distributions with the help of the API, e.g. the
        :class:`.ContainerLengthDistributionManager`,
        :class:`.StorageRequirementDistributionManager`,
        :class:`.ModeOfTransportDistributionManager`,
        :class:`.TruckArrivalDistributionManager`,
        or similar.
        By default, no schedules and no vehicles exist.

        Args:
            file_name: The file name of an SQLite database that will reside in ``<project root>/data/databases/``
            overwrite: Whether to overwrite an existing database
            **seeder_options: In case the database is seeded with default values, some variations exist that the user
                can choose from. The following options exist:

        Keyword Args:
            assume_tas (bool): If a truck appointment system (TAS) is assumed, the corresponding truck arrival
                distribution is picked.
        """
        if self.sqlite_database_connection is None:
            raise RuntimeError("No SQLite database connection available.")
        if self.peewee_sqlite_db is not None or self.peewee_postgres_db is not None:
            self._close_and_reset_db()
        self.peewee_sqlite_db = self.sqlite_database_connection.choose_database(
            file_name, create=True, reset=overwrite, **seeder_options
        )
        DataSummariesCache.reset_cache()

    def list_all_postgresql_databases(self) -> list[str]:
        """List the available PostgreSQL scenarios for the configured isolation mode."""
        if self.postgres_database_connection is None:
            raise RuntimeError("No PostgreSQL database connection available.")
        return self.postgres_database_connection.list_all_postgresql_databases()

    def load_existing_postgresql_database(self, database_name: str) -> None:
        """
        Args:
            database_name: The schema or database name of an existing PostgreSQL scenario.
        """
        if self.postgres_database_connection is None:
            raise RuntimeError("No PostgreSQL database connection available.")
        if self.peewee_sqlite_db is not None or self.peewee_postgres_db is not None:
            self._close_and_reset_db()
        self.peewee_postgres_db = self.postgres_database_connection.choose_database(
            database_name, create=False, reset=False
        )
        DataSummariesCache.reset_cache()

    def create_new_postgresql_database(
        self, database_name: str, overwrite: bool = False, **seeder_options
    ) -> None:
        """
        All required tables are created and all input distributions are seeded with default values. These can be simply
        overwritten by the use-case specific distributions with the help of the API, e.g. the
        :class:`.ContainerLengthDistributionManager`,
        :class:`.StorageRequirementDistributionManager`,
        :class:`.ModeOfTransportDistributionManager`,
        :class:`.TruckArrivalDistributionManager`,
        or similar.
        By default, no schedules and no vehicles exist.

        Args:
            database_name: The schema or database name for the new scenario, depending on the isolation mode.
            overwrite: Whether to overwrite an existing scenario.
            **seeder_options: In case the database is seeded with default values, some variations exist that the user
                can choose from. The following options exist:

        Keyword Args:
            assume_tas (bool): If a truck appointment system (TAS) is assumed, the corresponding truck arrival
                distribution is picked.
        """
        if self.postgres_database_connection is None:
            raise RuntimeError("No PostgreSQL database connection available.")
        if self.peewee_sqlite_db is not None or self.peewee_postgres_db is not None:
            self._close_and_reset_db()
        self.peewee_postgres_db = self.postgres_database_connection.choose_database(
            database_name, create=True, reset=overwrite, **seeder_options
        )
        DataSummariesCache.reset_cache()

    def delete_postgresql_database(self, database_name: str) -> None:
        """Delete a PostgreSQL scenario, closing it first if it is active."""
        if self.postgres_database_connection is None:
            raise RuntimeError("No PostgreSQL database connection available.")
        if self.peewee_postgres_db is not None:
            active_name = self.postgres_database_connection.active_scenario_name
            if active_name == database_name:
                self._close_and_reset_db()
        self.postgres_database_connection.delete_database(database_name)

    def close_current_connection(self) -> None:
        """Close the current SQLite or PostgreSQL connection."""
        if self.database == DatabaseType.POSTGRESQL and self.postgres_database_connection is None:
            raise RuntimeError("No PostgreSQL database connection available.")
        if self.database == DatabaseType.SQLITE and self.sqlite_database_connection is None:
            raise RuntimeError("No SQLite database connection available.")
        if self.peewee_sqlite_db is not None or self.peewee_postgres_db is not None:
            self._close_and_reset_db()
        else:
            raise NoCurrentConnectionException(
                "You must first create a connection to a SQLite or PostgreSQL database."
            )

    def _close_and_reset_db(self):
        if self.peewee_sqlite_db is not None:
            path_to_sqlite_database = self.sqlite_database_connection.path_to_sqlite_database
            self.logger.debug("Closing current database connection %s.", path_to_sqlite_database)
            sqlite_db = self.peewee_sqlite_db
            if self.sqlite_database_connection.sqlite_db_connection is sqlite_db:
                self.sqlite_database_connection.close_database()
            else:
                sqlite_db.close()
                if database_proxy.obj is sqlite_db:
                    database_proxy.initialize(None)
                set_models_schema(None)
                self.sqlite_database_connection.sqlite_db_connection = None
                self.sqlite_database_connection.path_to_sqlite_database = ""
            self.peewee_sqlite_db = None
        if self.peewee_postgres_db is not None:
            self.logger.debug(
                "Closing current database connection %s.",
                self.postgres_database_connection.path_to_postgresql_database,
            )
            self.postgres_database_connection.close_database()
            self.peewee_postgres_db = None
        DataSummariesCache.reset_cache()
