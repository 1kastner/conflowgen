from __future__ import annotations

import datetime
import os
import sys

import openpyxl.worksheet.worksheet

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.api.export_container_flow_manager import ExportContainerFlowManager
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.create_reports import (
    create_analyses_pdf,
    create_previews_pdf,
)
from conflowgen.cli.spreadsheet.database_connector import (
    ConnectedDatabase,
    connect_to_existing_database,
    create_new_database,
    create_new_sqlite_database,
    get_postgres_scenario_and_config,
)
from conflowgen.cli.spreadsheet.distribution_reader import read_distributions
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)
from conflowgen.database_connection.postgres_database_connection import PostgresDatabaseAlreadyExistsException


def _read_generation_properties(
    container_flow_generation_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> dict:
    container_flow_generation_properties = {}
    for row_index in range(
        DEFAULT_ROW_OFFSET_OF_TABLE + 1,
        container_flow_generation_sheet.max_row + 1,
    ):
        key = container_flow_generation_sheet[f"B{row_index}"].value
        value = container_flow_generation_sheet[f"C{row_index}"].value
        if key == "conflowgen_version":
            continue
        container_flow_generation_properties[key] = value
    print(
        "Parsed container flow generation properties: "
        f"{container_flow_generation_properties}"
    )
    if not container_flow_generation_properties["end_date"]:
        print("Please specify an end date for the container flow generation in the input spreadsheet!")
        sys.exit(1)
    if not container_flow_generation_properties["start_date"]:
        print("Please specify a start date for the container flow generation in the input spreadsheet!")
        sys.exit(1)
    try:
        for date_property in ("start_date", "end_date"):
            date_value = container_flow_generation_properties[date_property]
            if isinstance(date_value, datetime.datetime):
                container_flow_generation_properties[date_property] = date_value.date()
            elif isinstance(date_value, datetime.date):
                continue
            elif isinstance(date_value, str):
                container_flow_generation_properties[date_property] = datetime.date.fromisoformat(
                    date_value
                )
            else:
                raise TypeError
    except (TypeError, ValueError):
        print(
            "Please specify valid start and end dates for the container flow generation in the input spreadsheet!"
        )
        sys.exit(1)
    return container_flow_generation_properties


def _parse_ramp_periods(
    container_flow_generation_properties: dict,
) -> None:
    try:
        container_flow_generation_properties["ramp_up_period"] = int(container_flow_generation_properties["ramp_up_period"])
        container_flow_generation_properties["ramp_down_period"] = int(container_flow_generation_properties["ramp_down_period"])
    except (TypeError, ValueError):
        try:
            container_flow_generation_properties["ramp_up_period"] = (
                container_flow_generation_properties["ramp_up_period"]
                - container_flow_generation_properties["start_date"]
            )
            if container_flow_generation_properties["ramp_up_period"].total_seconds() < 0:
                print(
                    "Ramp-up period must be a date after the start date of the container flow generation!"
                )
                sys.exit(1)
            container_flow_generation_properties["ramp_down_period"] = (
                container_flow_generation_properties["end_date"]
                - container_flow_generation_properties["ramp_down_period"]
            )
            if container_flow_generation_properties["ramp_down_period"].total_seconds() < 0:
                print(
                    "Ramp-down period must be a date before the end date of the container flow generation!"
                )
                sys.exit(1)
        except (TypeError, ValueError):
            print(
                "Please specify valid ramp-up and ramp-down durations in the input spreadsheet!"
            )
            sys.exit(1)


def _load_workbook_into_database(
    source: str,
    to: str,
    overwrite: bool = False,
) -> ConnectedDatabase:

    try:
        workbook = openpyxl.load_workbook(source)
    except FileNotFoundError:
        print(f"The source file {source} does not exist!")
        sys.exit(1)

    try:
        connected_database = connect_to_existing_database(to)
    except FileNotFoundError:
        print(f"No existing SQLite database {to} found. Preparing a new one...")
        connected_database = create_new_database(to, overwrite=overwrite)
    except PostgresDatabaseAlreadyExistsException:
        if overwrite:
            scenario_name, postgres_config = get_postgres_scenario_and_config(to)
            if scenario_name is None:
                print(
                    "Please specify a scenario name in the PostgreSQL URL to overwrite an existing scenario."
                )
                sys.exit(1)
            print(f"Overwriting scenario '{scenario_name}' in existing PostgreSQL database at {to}...")
            database_chooser = DatabaseChooser(
                database=DatabaseChooser.DatabaseType.POSTGRESQL,
                postgres_connection_config=postgres_config,
            )
            database_chooser.create_new_postgresql_database(
                scenario_name, overwrite=True
            )
            connected_database = connect_to_existing_database(to)
        else:
            print(
                f"A PostgreSQL database already exists at {to}. "
                "Please use a different path or URL, or use --overwrite to overwrite it."
            )
            sys.exit(1)

    connected_database = create_new_database(to, overwrite=overwrite)
    container_flow_generation_manager = ContainerFlowGenerationManager()
    container_flow_generation_properties = _read_generation_properties(
        workbook["Container flow generation"]
    )
    _parse_ramp_periods(container_flow_generation_properties)
    print(
        "Updated container flow generation properties: "
        f"{container_flow_generation_properties}"
    )
    container_flow_generation_manager.set_properties(
        **container_flow_generation_properties
    )
    print(
        "Set container flow generation properties: "
        f"{container_flow_generation_manager.get_properties()}"
    )

    read_distributions(workbook)
    add_scheduled_vehicles(workbook)
    workbook.close()
    return connected_database


def create_previews(
        source: str, 
        to: str,
        overwrite: bool = False
    ) -> None:
    """
    Prepare a workbook scenario and create previews without generating containers.
    
    Args:
        source: The path to the XLSX file.
        to: The path where the previews will be saved.
        overwrite: Whether to overwrite existing previews.
    """
    connected_database = _load_workbook_into_database(source, to, overwrite=overwrite)
    create_previews_pdf(to, overwrite=overwrite)
    print(
        "Previews have been created. Please review them before running "
        "create_container_flow."
    )


def create_container_flow(
    source: str,
    to: str,
    overwrite: bool,
    analyses: bool = False,
) -> None:
    """
    Generate container flow data, optionally reusing current prepared previews.
    
    Args:
        source: The path to the XLSX file.
        to: The path where the container flow data will be saved.
        overwrite: Whether to overwrite existing container flow data.
        analyses: Whether to create analysis reports after generating the container flow.
    """
    try:
        print("Try to connect to the existing database...")
        connected_database = connect_to_existing_database(to)
    except FileNotFoundError:
        print(f"No existing SQLite database {to} found. Preparing a new one...")
        database_chooser = DatabaseChooser()
        database_chooser.create_new_sqlite_database(to, overwrite=overwrite)
        connected_database = connect_to_existing_database(to)
    except PostgresDatabaseAlreadyExistsException:
        if overwrite:
            scenario_name, postgres_config = get_postgres_scenario_and_config(to)
            if scenario_name is None:
                print(
                    "Please specify a scenario name in the PostgreSQL URL to overwrite an existing scenario."
                )
                return
            print(f"Overwriting scenario '{scenario_name}' in existing PostgreSQL database at {to}...")
            database_chooser = DatabaseChooser(
                database=DatabaseChooser.DatabaseType.POSTGRESQL,
                postgres_connection_config=postgres_config,
            )
            database_chooser.create_new_postgresql_database(
                scenario_name, overwrite=True
            )
            connected_database = connect_to_existing_database(to)
        else:
            print(
                f"A PostgreSQL database already exists at {to}. "
                "Please use a different path or URL, or use --overwrite to overwrite it."
            )
        return

    file_path_without_ending = connected_database.output_path_without_ending
    path_to_analyses = file_path_without_ending + "_analyses.pdf"
   
    container_flow_generation_manager = ContainerFlowGenerationManager()
    if (
        container_flow_generation_manager.container_flow_data_exists()
        and not overwrite
    ):
        print(
            "Container flow data already exists in the prepared database. "
            "Use --overwrite to generate it again."
        )
        return

    print("Generating container flow data...")
    container_flow_generation_manager.generate()

    if analyses:
        create_analyses_pdf(path_to_analyses, overwrite=overwrite)

    print("Exporting container flow data to CSV...")
    path_to_export_folder = os.path.dirname(file_path_without_ending)
    ExportContainerFlowManager().export(
        folder_name=file_path_without_ending + "_CSV_Export",
        path_to_export_folder=path_to_export_folder,
        overwrite=overwrite,
    )
    print("Creating container flow data has finished!")
