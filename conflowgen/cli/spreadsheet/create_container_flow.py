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
from conflowgen.cli.spreadsheet.distribution_reader import read_distributions
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)


def _read_generation_properties(
    container_flow_generation_sheet: openpyxl.worksheet.worksheet.Worksheet,
) -> dict:
    container_flow_generation_properties = {}
    for row_index in range(
        DEFAULT_ROW_OFFSET_OF_TABLE + 1,
        container_flow_generation_sheet.max_row,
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


def _prepare_container_flow_database(
    file_path: str, overwrite: bool, include_preview_output: bool = True
) -> str | None:
    """Create and configure a SQLite scenario without generating containers."""
    print(f"Read XLSX file at {file_path} to prepare the container flow scenario")
    if not os.path.isfile(file_path):
        print(f"The file {file_path} does not exist!")
        return None

    file_path_without_ending = os.path.splitext(file_path)[0]
    path_to_sqlite_file = file_path_without_ending + ".sqlite"
    output_paths = [path_to_sqlite_file]
    if include_preview_output:
        output_paths.append(file_path_without_ending + "_previews.pdf")
    for output_path in output_paths:
        if os.path.isfile(output_path) and not overwrite:
            print(f"The file {output_path} already exists!")
            return None
    if os.path.isfile(path_to_sqlite_file):
        print(f"The file {path_to_sqlite_file} will be overwritten")

    workbook = openpyxl.load_workbook(file_path)
    DatabaseChooser().create_new_sqlite_database(
        path_to_sqlite_file,
        overwrite=overwrite,
    )
    print(f"Create container flow database: {path_to_sqlite_file}")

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
    return file_path_without_ending


def create_previews(file_path: str, overwrite: bool = False) -> None:
    """Prepare a workbook scenario and create previews without generating containers."""
    file_path_without_ending = _prepare_container_flow_database(
        file_path, overwrite
    )
    if file_path_without_ending is None:
        return
    create_previews_pdf(file_path_without_ending, overwrite=overwrite)
    print(
        "Previews have been created. Review them before running "
        "create_container_flow."
    )


def _get_preview_reuse_issue(
    file_path: str, file_path_without_ending: str
) -> str | None:
    if not os.path.isfile(file_path):
        return f"The file {file_path} does not exist!"
    path_to_sqlite_file = file_path_without_ending + ".sqlite"
    path_to_previews = file_path_without_ending + "_previews.pdf"
    if not os.path.isfile(path_to_sqlite_file) or not os.path.isfile(path_to_previews):
        return (
            "No prepared previews were found. Run 'conflowgen create_previews "
            f"{file_path}' before create_container_flow."
        )
    workbook_modification_time = os.path.getmtime(file_path)
    if (
        os.path.getmtime(path_to_sqlite_file) < workbook_modification_time
        or os.path.getmtime(path_to_previews) < workbook_modification_time
    ):
        return (
            "The workbook is newer than its previews. Run 'conflowgen "
            f"create_previews {file_path} --overwrite' before create_container_flow."
        )
    return None


def create_container_flow(
    file_path: str, overwrite: bool, reports: bool = False
) -> None:
    """Generate container flow data, optionally reusing current prepared previews."""
    file_path_without_ending = os.path.splitext(file_path)[0]
    path_to_sqlite_file = file_path_without_ending + ".sqlite"
    path_to_analyses = file_path_without_ending + "_analyses.pdf"
    if reports and os.path.isfile(path_to_analyses) and not overwrite:
        print(f"The file {path_to_analyses} already exists!")
        return

    preview_reuse_issue = _get_preview_reuse_issue(
        file_path, file_path_without_ending
    )
    if preview_reuse_issue is not None:
        prepared_path = _prepare_container_flow_database(
            file_path,
            overwrite,
            include_preview_output=reports,
        )
        if prepared_path is None:
            return
        if reports:
            create_previews_pdf(file_path_without_ending, overwrite=overwrite)

    DatabaseChooser().load_existing_sqlite_database(path_to_sqlite_file)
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

    if reports:
        create_analyses_pdf(file_path_without_ending, overwrite=overwrite)

    print("Exporting container flow data to CSV...")
    path_to_export_folder = os.path.dirname(file_path_without_ending)
    ExportContainerFlowManager().export(
        folder_name=file_path_without_ending + "_CSV_Export",
        path_to_export_folder=path_to_export_folder,
        overwrite=overwrite,
    )
    print("Creating container flow data has finished!")
