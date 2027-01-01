from __future__ import annotations

import datetime
import logging
import os
import sys

import openpyxl.worksheet.worksheet
from openpyxl.reader.excel import SUPPORTED_FORMATS

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser, DatabaseType
from conflowgen.api.export_container_flow_manager import ExportContainerFlowManager
from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    SCHEDULED_VEHICLES_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.create_reports import (
    create_analyses_pdf,
    create_comparisons_pdf,
    create_previews_pdf,
)
from conflowgen.cli.spreadsheet.database_connector import (
    ConnectedDatabase,
    connect_to_existing_database,
    create_new_database,
    get_postgres_scenario_and_config,
)
from conflowgen.cli.spreadsheet.distribution_reader import read_distributions
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)
from conflowgen.cli.spreadsheet.sheet_builders.instructions import INSTRUCTIONS_SHEET
from conflowgen.cli.spreadsheet.sheet_builders.metadata import (
    SPREADSHEET_TEMPLATE_VERSION,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.postgres_database_connection import (
    PostgresDatabaseAlreadyExistsException,
    PostgresDatabaseIsMissingException,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.flow_generator.container_flow_generation_service import (
    ContainerFlowGenerationService,
)
from conflowgen.metadata import __version__


def _read_generation_properties(
    container_flow_generation_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> dict:
    container_flow_generation_properties = {}
    logger = logging.getLogger("conflowgen")
    for row_index in range(
        DEFAULT_ROW_OFFSET_OF_TABLE + 1,
        container_flow_generation_sheet.max_row + 1,
    ):
        key = container_flow_generation_sheet[f"B{row_index}"].value
        value = container_flow_generation_sheet[f"C{row_index}"].value
        if key == "conflowgen_version":
            if value != __version__:
                logger.warning(
                    "Container flow generation version mismatch: found %s; expected %s.",
                    value,
                    __version__,
                )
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


DEFAULT_EXTENSION = ".xlsx"


def _load_workbook_into_database(
    source: str,
    to: str | None = None,
    overwrite: bool = False,
) -> ConnectedDatabase:

    pathname, extension = os.path.splitext(source)
    if not extension:
        print(
            f"The source file {pathname} does not have a file extension."
        )
        source = source + DEFAULT_EXTENSION
    if extension not in SUPPORTED_FORMATS:
        print(
            f"The source file {source} has an unsupported file extension '{extension}'. "
            f"Supported extensions are: {SUPPORTED_FORMATS}"
        )
        print("Trying to guess the related file extension by appending '.xlsx' to the source path...")
        source = source + extension

    try:
        workbook = openpyxl.load_workbook(source)
    except FileNotFoundError:
        print(f"The source file {source} does not exist!")
        sys.exit(1)

    logger = logging.getLogger("conflowgen")
    expected_sheets = (
        INSTRUCTIONS_SHEET,
        "Container flow generation",
        CONTAINER_LENGTH_DISTRIBUTION_SHEET,
        CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
        STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
        MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
        TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
        CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
        SCHEDULED_VEHICLES_SHEET,
        "ConFlowGen metadata",
    )
    for sheet_name in expected_sheets:
        if sheet_name not in workbook.sheetnames:
            logger.warning(
                "The Excel workbook does not contain the expected '%s' sheet.",
                sheet_name,
            )

    if "ConFlowGen metadata" in workbook.sheetnames:
        template_version = workbook["ConFlowGen metadata"]["C6"].value
        if template_version != SPREADSHEET_TEMPLATE_VERSION:
            logger.warning(
                "Excel template format version mismatch: found %s; expected %s.",
                template_version,
                SPREADSHEET_TEMPLATE_VERSION,
            )

    if to is None:
        to = os.path.splitext(source)[0] + ".sqlite"

    connected_database = connect_to_database_helper(to, overwrite)
    print("Preparing container flow generation properties...")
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

    if overwrite:
        print("Clearing previous container flow data...")
        ContainerFlowGenerationService.clear_previous_container_flow()
        Schedule.delete().execute()
        DataSummariesCache.reset_cache()
    else:
        if container_flow_generation_manager.container_flow_data_exists():
            connected_database.container_flow_data_exists = True

    read_distributions(workbook)
    add_scheduled_vehicles(workbook)
    workbook.close()
    return connected_database


def connect_to_database_helper(
        resource: str,
        overwrite: bool,
) -> ConnectedDatabase:
    try:
        connected_database = connect_to_existing_database(resource)
    except FileNotFoundError:
        print(f"No existing SQLite database {resource} found. Preparing a new one...")
        connected_database = create_new_database(resource, overwrite=overwrite)
    except PostgresDatabaseIsMissingException:
        print(f"No existing PostgreSQL scenario {resource} found. Preparing a new one...")
        connected_database = create_new_database(resource, overwrite=overwrite)
    except PostgresDatabaseAlreadyExistsException:
        if overwrite:
            scenario_name, postgres_config = get_postgres_scenario_and_config(resource)
            if scenario_name is None:
                print(
                    "Please specify a scenario name in the PostgreSQL URL to overwrite an existing scenario."
                )
                sys.exit(1)
            print(f"Overwriting scenario '{scenario_name}' in existing PostgreSQL database at {resource}...")
            database_chooser = DatabaseChooser(
                database=DatabaseType.POSTGRESQL,
                postgres_connection_config=postgres_config,
            )
            database_chooser.create_new_postgresql_database(
                scenario_name, overwrite=True
            )
            connected_database = connect_to_existing_database(resource)
        else:
            print(
                f"A PostgreSQL database already exists at {resource}. "
                "Please use a different path or URL, or use --overwrite to overwrite it."
            )
            sys.exit(1)

    print(f"Connected to database {connected_database}.")
    print(ContainerFlowGenerationManager().get_properties())
    return connected_database


def create_previews(
    source: str,
    to: str | None = None,
    overwrite: bool = False,
) -> None:
    """
    Prepare a workbook scenario and create previews without generating containers.

    Args:
        source: The path to the XLSX file.
        to: The destination of the preview PDF file (based on the SQL backend). The file ending will be added automatically.
        overwrite: Whether to overwrite existing previews.
    """
    to = _derive_to_from_source(source, to)

    connected_database = _load_workbook_into_database(source, to, overwrite=overwrite)

    create_previews_pdf(
        connected_database.output_path_without_ending, overwrite=overwrite
    )
    print(
        "Previews have been created. Please review them before running "
        "'create_container_flow'."
    )


def _derive_to_from_source(source, to):
    if to is None:
        to = os.path.splitext(source)[0] + ".sqlite"
    return to


def create_analyses(
    source: str,
    to: str | None = None,
    overwrite: bool = False,
) -> None:
    """
    Create analyses without generating containers.

    Args:
        source: The path to the XLSX file.
        to: The destination of the analysis PDF file (based on the SQL backend). The file ending will be added automatically.
        overwrite: Whether to overwrite existing analyses.
    """
    to = _derive_to_from_source(source, to)

    connected_database = connect_to_database_helper(source, overwrite=False)

    create_analyses_pdf(
        connected_database.output_path_without_ending, overwrite=overwrite
    )


def create_comparisons(
    source: str,
    to: str | None = None,
    overwrite: bool = False,
) -> None:
    """
    Create a preview-versus-analysis PDF from an existing, generated scenario.

    Args:
        source: The path to an existing SQLite database or a PostgreSQL scenario URL.
        to: Optional output base path (a trailing .pdf is allowed).
        overwrite: Whether to replace an existing comparison PDF, never the source database.
    """
    connected_database = connect_to_existing_database(source)
    if not connected_database.container_flow_data_exists:
        raise ValueError(
            "No generated container flow data exists in the source database. "
            "Run create_container_flow first."
        )

    output_base = connected_database.output_path_without_ending
    if to is not None:
        output_base = os.path.splitext(to)[0] if to.lower().endswith(".pdf") else to
    create_comparisons_pdf(
        output_base,
        overwrite=overwrite,
        scenario_name=connected_database.scenario_name,
    )


def create_container_flow(
    source: str,
    to: str | None = None,
    overwrite: bool = False,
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
    to = _derive_to_from_source(source, to)

    connected_database = _load_workbook_into_database(source, to, overwrite=True)
    if not connected_database:
        print("Container flow data already exists in the database. Use '--overwrite' to generate it again.")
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

    file_path_without_ending = connected_database.output_path_without_ending
    if analyses:
        create_analyses_pdf(file_path_without_ending, overwrite=overwrite)

    print("Exporting container flow data to CSV...")
    path_to_export_folder = os.path.dirname(file_path_without_ending)
    ExportContainerFlowManager().export(
        folder_name=file_path_without_ending + "_CSV_Export",
        path_to_export_folder=path_to_export_folder,
        overwrite=overwrite,
    )
    print("Creating container flow data has finished!")
