from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.database_connection.postgres_database_connection import (
    DATABASE_ISOLATION,
    SCHEMA_ISOLATION,
    PostgresConnectionConfig,
)
from conflowgen.domain_models.base_model import database_proxy


@dataclass
class ConnectedDatabase:
    database_chooser: DatabaseChooser
    scenario_name: str | None
    output_path_without_ending: str
    container_flow_data_exists: bool = False

    def __str__(self) -> str:
        scenario_name_display = self.scenario_name if self.scenario_name else "<N/A>"
        return (
            f"{self.database_chooser.database.value}"
            f" with scenario {scenario_name_display}"
            f" and output path {self.output_path_without_ending}"
        )


def is_postgresql_url(source: str) -> bool:
    """Return whether a source is a PostgreSQL connection URL."""
    return urlsplit(source).scheme in ("postgresql", "postgres")


def get_postgres_scenario_and_config(
    postgres_url: str,
) -> tuple[str, PostgresConnectionConfig]:
    parsed_url = urlsplit(postgres_url)
    scenario_name = unquote(parsed_url.fragment)
    if scenario_name:
        isolation_mode = SCHEMA_ISOLATION
    else:
        scenario_name = unquote(parsed_url.path[1:])
        isolation_mode = DATABASE_ISOLATION
    if not scenario_name:
        raise ValueError(
            "The PostgreSQL URL must include a database name, with an optional "
            "#scenario fragment for schema isolation."
        )
    postgres_config = PostgresConnectionConfig.from_url(
        postgres_url, isolation_mode=isolation_mode
    )
    return scenario_name, postgres_config


def connect_to_existing_database(source: str) -> ConnectedDatabase:
    """
    Connect to a SQLite file or a PostgreSQL scenario identified by its URL.

    Args:
        source: The path to the SQLite file or the PostgreSQL URL.
    """
    current_database = database_proxy.obj
    if current_database is not None and not current_database.is_closed():
        current_database.close()

    scenario_name = None

    if is_postgresql_url(source):
        scenario_name, postgres_config = get_postgres_scenario_and_config(source)
        database_chooser = DatabaseChooser(
            database=DatabaseChooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=postgres_config,
        )
        database_chooser.load_existing_postgresql_database(scenario_name)
        print(f"Connected to PostgreSQL database {postgres_config.database} with scenario {scenario_name}.")
        output_path_without_ending = os.path.join(os.curdir, scenario_name)
    else:
        source = os.path.abspath(source)
        if not source.endswith(".sqlite"):
            source += ".sqlite"
        if not os.path.isfile(source):
            raise FileNotFoundError(f"The file {source} does not exist!")
        database_chooser = DatabaseChooser()
        database_chooser.load_existing_sqlite_database(source)
        print(f"Connected to SQLite database {source}.")
        output_path_without_ending = os.path.splitext(source)[0]
        scenario_name = ContainerFlowGenerationManager().get_properties()["name"]
        if not scenario_name:
            scenario_name = os.path.basename(output_path_without_ending)

    return ConnectedDatabase(
        database_chooser,
        scenario_name,
        output_path_without_ending,
        ContainerFlowGenerationManager().container_flow_data_exists(),
    )


def create_new_database(source: str, overwrite: bool = False) -> ConnectedDatabase:
    """
    Create a new SQLite file or a PostgreSQL scenario identified by its URL.

    Args:
        source: The path to the SQLite file or the PostgreSQL URL.
        overwrite: Whether to overwrite an existing database.
    """
    if is_postgresql_url(source):
        return _create_new_postgresql_database(source, overwrite=overwrite)
    return _create_new_sqlite_database(source, overwrite=overwrite)


def _create_new_sqlite_database(
    file_path: str, overwrite: bool = False
) -> ConnectedDatabase:
    """Create a SQLite scenario and return its initialized database chooser."""
    file_path = os.path.abspath(file_path)
    database_chooser = DatabaseChooser()
    database_chooser.create_new_sqlite_database(file_path, overwrite=overwrite)
    return ConnectedDatabase(
        database_chooser,
        None,
        os.path.splitext(os.path.abspath(file_path))[0],
    )


def _create_new_postgresql_database(
    postgres_url: str, overwrite: bool = False
) -> ConnectedDatabase:
    """Create a PostgreSQL scenario and return its initialized database chooser."""
    scenario_name, postgres_config = get_postgres_scenario_and_config(postgres_url)
    database_chooser = DatabaseChooser(
        database=DatabaseChooser.DatabaseType.POSTGRESQL,
        postgres_connection_config=postgres_config,
    )
    database_chooser.create_new_postgresql_database(scenario_name, overwrite=overwrite)
    output_path_without_ending = os.path.join(os.curdir, scenario_name)
    return ConnectedDatabase(
        database_chooser,
        scenario_name,
        output_path_without_ending,
    )
