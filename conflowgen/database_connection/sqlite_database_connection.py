from __future__ import annotations

import logging
import os
from typing import ClassVar

from peewee import SqliteDatabase

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.repositories.random_seed_store_repository import (
    get_initialised_random_object,
)
from conflowgen.database_connection.create_tables import (
    create_tables,
    ensure_table_modification_tracking,
    set_models_schema,
)
from conflowgen.database_connection.random_order import set_random_order_seed
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.vehicle import Barge, DeepSeaVessel, Feeder, Train, Truck
from conflowgen.metadata import __version__


class SqliteDatabaseIsMissingException(Exception):
    """Raised when a requested SQLite database file does not exist."""


class SqliteDatabaseAlreadyExistsException(Exception):
    """Raised when a SQLite database file already exists and overwrite was not requested."""


class AmbiguousParameterException(Exception):
    """Raised when both a file path and a URL are provided, making the target ambiguous."""


class SqliteDatabaseConnection:
    """
    The SQLite database stores all content from the API calls to enable reproducible results.
    See :class:`.DatabaseChooser` for more information.
    """

    SQLITE_DEFAULT_SETTINGS: ClassVar[dict[str, object]] = {
        # compare with recommended settings from
        # https://docs.peewee-orm.com/en/latest/peewee/database.html
        "journal_mode": "wal",
        "cache_size": -32 * 1024,  # counted in KiB, thus this means 32 MB cache
        "foreign_keys": 1,
        "ignore_check_constraints": 0,
        "synchronous": 0,
    }

    SQLITE_DEFAULT_DIR = os.path.abspath(
        os.path.join(
            os.path.dirname(os.path.realpath(__file__)), os.pardir, "data", "databases"
        )
    )

    def __init__(self, sqlite_databases_directory: str | None = None):
        self.seeded_random = None

        if sqlite_databases_directory is None:
            sqlite_databases_directory = self.SQLITE_DEFAULT_DIR
        sqlite_databases_directory = os.path.abspath(sqlite_databases_directory)
        self.sqlite_databases_directory = sqlite_databases_directory
        self.path_to_sqlite_database = ""

        self.logger = logging.getLogger("conflowgen")

        if not os.path.isdir(self.sqlite_databases_directory):
            self.logger.debug(
                "Creating SQLite directory at %s",
                sqlite_databases_directory,
            )
            os.makedirs(self.sqlite_databases_directory, exist_ok=True)

        self.sqlite_db_connection = None

    def list_all_sqlite_databases(self) -> list[str]:
        sqlite_databases = [
            _file
            for _file in os.listdir(self.sqlite_databases_directory)
            if _file.endswith(".sqlite")
        ]
        return sqlite_databases

    def choose_database(
        self,
        database_name: str,
        create: bool = False,
        reset: bool = False,
        **seeder_options,
    ) -> SqliteDatabase:
        if database_name == ":memory:":
            self.path_to_sqlite_database = ":memory:"
            sqlite_database_existed_before = False
        else:
            self.path_to_sqlite_database, sqlite_database_existed_before = (
                self._load_or_create_sqlite_file_on_hard_drive(
                    database_name=database_name, create=create, reset=reset
                )
            )

        self.logger.debug("Opening file %s", self.path_to_sqlite_database)
        set_models_schema(None)
        self.sqlite_db_connection = SqliteDatabase(
            self.path_to_sqlite_database, pragmas=self.SQLITE_DEFAULT_SETTINGS
        )
        database_proxy.initialize(self.sqlite_db_connection)
        self.sqlite_db_connection.connect()

        self.logger.debug("journal_mode: %s", self.sqlite_db_connection.journal_mode)
        self.logger.debug("cache_size: %s", self.sqlite_db_connection.cache_size)
        self.logger.debug("page_size: %s", self.sqlite_db_connection.page_size)
        self.logger.debug("foreign_keys: %s", self.sqlite_db_connection.foreign_keys)

        if not sqlite_database_existed_before or reset:
            self.logger.debug(
                "Creating new database at %s",
                self.path_to_sqlite_database,
            )
            create_tables(self.sqlite_db_connection)
            self.logger.debug("Seed with default values...")
            seed_all_distributions(**seeder_options)
        else:
            self.logger.debug(
                "Open existing database at %s",
                self.path_to_sqlite_database,
            )
            ensure_table_modification_tracking(self.sqlite_db_connection)

        container_flow_properties: ContainerFlowGenerationProperties | None = (
            ContainerFlowGenerationProperties.get_or_none()
        )
        if container_flow_properties is not None:
            self.logger.debug("name: %s", container_flow_properties.name)
            self.logger.debug("start_date: %s", container_flow_properties.start_date)
            self.logger.debug("end_date: %s", container_flow_properties.end_date)
            self.logger.debug("generated_at: %s", container_flow_properties.generated_at)
            self.logger.debug(
                "last_updated_at: %s",
                container_flow_properties.last_updated_at,
            )
            self.logger.debug(
                "transportation_buffer: %s",
                container_flow_properties.transportation_buffer,
            )
            if container_flow_properties.conflowgen_version != __version__:
                self.logger.warning(
                    "The SQLite database was created with ConFlowGen version %s, "
                    "but the current version is %s. Consider recreating the database.",
                    container_flow_properties.conflowgen_version,
                    __version__,
                )

        for vehicle in (DeepSeaVessel, Feeder, Barge, Train, Truck, Container):
            self.logger.debug(
                "Number entries in table '%s': %s",
                vehicle.__name__,
                vehicle.select().count(),
            )

        self.seeded_random = get_initialised_random_object(self.__class__.__name__)
        random_bits = self.seeded_random.getrandbits(100)
        set_random_order_seed(self.sqlite_db_connection, random_bits)

        return self.sqlite_db_connection

    def close_database(self) -> None:
        """Close the active SQLite connection and release global model state."""
        if self.sqlite_db_connection is None:
            raise RuntimeError(
                "You must first create a connection to a SQLite database before closing it."
            )
        current = self.sqlite_db_connection
        self.sqlite_db_connection = None
        if not current.is_closed():
            current.close()
        if database_proxy.obj is current:
            database_proxy.initialize(None)
        set_models_schema(None)
        self.path_to_sqlite_database = ""

    def delete_database(self, database_name: str) -> None:
        path_to_sqlite_database = self._get_path_to_database(database_name)
        if os.path.isfile(path_to_sqlite_database):
            self.logger.debug("Deleting database at %s", path_to_sqlite_database)
            os.remove(path_to_sqlite_database)
        else:
            raise SqliteDatabaseIsMissingException(path_to_sqlite_database)

    def _load_or_create_sqlite_file_on_hard_drive(
        self, database_name: str, create: bool, reset: bool
    ) -> tuple[str, bool]:
        path_to_sqlite_database = self._get_path_to_database(database_name)
        sqlite_database_existed_before = os.path.isfile(path_to_sqlite_database)
        if sqlite_database_existed_before:
            if create and not reset:
                raise SqliteDatabaseAlreadyExistsException(path_to_sqlite_database)
            if reset:
                self.logger.debug("Deleting old database at %s", path_to_sqlite_database)
                os.remove(path_to_sqlite_database)
        else:
            if not create:
                raise SqliteDatabaseIsMissingException(path_to_sqlite_database)
            if create:
                self.logger.debug(
                    "No previous database detected, creating new at %s",
                    path_to_sqlite_database,
                )
        return path_to_sqlite_database, sqlite_database_existed_before

    def _get_path_to_database(self, database_name: str) -> str:
        return os.path.join(self.sqlite_databases_directory, database_name)
