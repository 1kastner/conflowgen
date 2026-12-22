from __future__ import annotations

import os

import openpyxl
import openpyxl.styles

from conflowgen import metadata
from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.input_spreadsheet_distribution_sheets import (
    create_distribution_sheets,
)
from conflowgen.cli.spreadsheet.input_spreadsheet_scheduled_vehicles import (
    add_example_vehicles,
    create_scheduled_vehicles_sheet,
)
from conflowgen.cli.spreadsheet.workbook_utils import (
    configure_editable_columns,
    create_sheet,
    protect_workbook,
)


def create_input_spreadsheet(file_path: str, overwrite: bool) -> None:
    """Create an Excel workbook containing ConFlowGen input templates."""
    print(f"Create XLSX file at {file_path}")
    if os.path.isfile(file_path):
        if not overwrite:
            print(f"The file {file_path} already exists!")
            return
        print(f"The file {file_path} will be overwritten")

    workbook = openpyxl.Workbook()
    metadata_sheet = create_sheet(workbook, "ConFlowGen metadata", 0)
    metadata_sheet["B4"] = "Version"
    metadata_sheet["C4"] = metadata.__version__
    metadata_sheet["B5"] = "Description"
    metadata_sheet["C5"] = metadata.__description__

    DatabaseChooser().create_new_sqlite_database(":memory:")
    add_example_vehicles()

    container_flow_generation_sheet = create_sheet(
        workbook, "Container flow generation"
    )
    container_flow_generation_properties = (
        ContainerFlowGenerationManager().get_properties()
    )
    for row_index, (key, value) in enumerate(
        container_flow_generation_properties.items(),
        start=DEFAULT_ROW_OFFSET_OF_TABLE,
    ):
        container_flow_generation_sheet[f"B{row_index}"] = key
        container_flow_generation_sheet[f"C{row_index}"] = value
        container_flow_generation_sheet[
            f"C{row_index}"
        ].protection = openpyxl.styles.Protection(locked=False)
    configure_editable_columns(container_flow_generation_sheet, 3, 3)

    create_distribution_sheets(workbook)
    create_scheduled_vehicles_sheet(workbook)

    del workbook["Sheet"]
    for sheet in workbook:
        for column in "ABCDEFGHIJ":
            sheet.column_dimensions[column].width = 20

    workbook.active = metadata_sheet
    protect_workbook(workbook)
    workbook.save(file_path)
