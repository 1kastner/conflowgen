from __future__ import annotations

import os

import openpyxl
from openpyxl.reader.excel import SUPPORTED_FORMATS

from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.cli.spreadsheet.sheet_builders import (
    add_distribution_sum_checks,
    add_distribution_visualizations,
    add_example_vehicles,
    create_container_flow_properties_sheet,
    create_distribution_sheets,
    create_instructions_sheet,
    create_metadata_sheet,
    create_scheduled_vehicles_sheet,
)
from conflowgen.cli.spreadsheet.workbook_utils import protect_workbook

DEFAULT_EXTENSION = ".xlsx"


def create_input_spreadsheet(file_path: str, overwrite: bool) -> None:
    """
    Args:
        file_path: The path to the XLSX file to create.
        overwrite: Whether to overwrite an existing file.

    Create an Excel workbook containing ConFlowGen input templates.
    """

    pathname, extension = os.path.splitext(file_path)

    if not extension:
        print(
            f"The source file {file_path} does not have a file extension. Adding '{DEFAULT_EXTENSION}' as the default extension."
        )
        file_path = pathname + DEFAULT_EXTENSION
    elif extension not in SUPPORTED_FORMATS:
        print(
            f"The source file {file_path} has an unsupported file extension '{extension}'. "
            f"Supported extensions are: {SUPPORTED_FORMATS}"
        )
        print(f"Trying to guess the related file extension by appending '{DEFAULT_EXTENSION}' to the source path...")
        file_path = pathname + DEFAULT_EXTENSION

    print(f"Create XLSX file at {file_path}")

    if os.path.isfile(file_path):
        if not overwrite:
            print(f"The file {file_path} already exists! Please add the flag '--overwrite' if you are sure that you want to overwrite it.")
            return
        print(f"The file {file_path} is overwritten")

    print("Load default values for container flow generation properties and distributions")
    DatabaseChooser().create_new_sqlite_database(":memory:")
    print("Create a few example vehicles to demonstrate the scheduled vehicles sheet")
    add_example_vehicles()

    workbook = openpyxl.Workbook()
    instructions_sheet = create_instructions_sheet(workbook)
    create_container_flow_properties_sheet(workbook)
    container_flow_generation_sheet = workbook["Container flow generation"]
    create_distribution_sheets(workbook)
    add_distribution_visualizations(workbook)
    add_distribution_sum_checks(workbook)
    create_scheduled_vehicles_sheet(workbook)
    create_metadata_sheet(workbook)

    for sheet in workbook:
        for column in "ABCDEFGHIJ":
            sheet.column_dimensions[column].width = 20

    container_flow_generation_sheet.column_dimensions["B"].width = 28
    container_flow_generation_sheet.column_dimensions["C"].width = 22
    container_flow_generation_sheet.column_dimensions["D"].width = 100

    workbook.active = instructions_sheet
    protect_workbook(workbook)
    del workbook["Sheet"]
    print(f"Save XLSX file at {os.path.abspath(file_path)}")
    workbook.save(file_path)
