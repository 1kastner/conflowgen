from __future__ import annotations

import datetime
import os
import sys

import openpyxl

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.api.export_container_flow_manager import ExportContainerFlowManager
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.distribution_reader import read_distributions
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)


def create_container_flow(file_path: str, overwrite: bool) -> None:
    """Read an input workbook and generate container flow data."""
    print(f"Read XLSX file at {file_path} to create container flows")

    if not os.path.isfile(file_path):
        print(f"The file {file_path} does not exists!")
        return

    workbook = openpyxl.load_workbook(file_path)
    file_path_without_ending = ".".join(file_path.split(".")[:-1])
    path_to_sqlite_file = os.path.join(
        os.path.dirname(file_path),
        file_path_without_ending + ".sqlite",
    )
    if os.path.isfile(path_to_sqlite_file):
        if not overwrite:
            print(f"The file {path_to_sqlite_file} already exists!")
            return
        print(f"The file {path_to_sqlite_file} will be overwritten")

    DatabaseChooser().create_new_sqlite_database(
        path_to_sqlite_file,
        overwrite=overwrite,
    )
    print(f"Create container flow database: {path_to_sqlite_file}")

    container_flow_generation_manager = ContainerFlowGenerationManager()
    container_flow_generation_sheet = workbook["Container flow generation"]
    container_flow_generation_properties = {}
    for row_index in range(
        DEFAULT_ROW_OFFSET_OF_TABLE,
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
                "Please specify valid ramp-up and ramp-down durations for the container flow generation in the input spreadsheet!"
            )
            sys.exit(1)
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

    print("Generating container flow data...")
    container_flow_generation_manager.generate()

    print("Exporting container flow data to CSV...")
    path_to_export_folder = os.path.dirname(file_path_without_ending)
    ExportContainerFlowManager().export(
        folder_name=file_path_without_ending + "_CSV_Export",
        path_to_export_folder=path_to_export_folder,
        overwrite=overwrite,
    )
    print("Creating container flow data has finished!")
