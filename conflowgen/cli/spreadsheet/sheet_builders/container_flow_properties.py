from __future__ import annotations

import openpyxl.styles
import openpyxl.workbook

from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.workbook_utils import (
    configure_editable_columns,
    create_sheet,
)

CONTAINER_FLOW_PROPERTY_EXPLANATIONS = {
    "name": "Optional scenario name. Use it to distinguish this container flow from other scenarios.",
    "start_date": (
        "Earliest day on which a scheduled vehicle arrives. Trucks delivering export containers may arrive earlier. "
        "Make sure the date is understood by your spreadsheet application as a date. "
        "Alternativelly, write it in YYYY-MM-DD format."
    ),
    "end_date": (
        "Latest day on which a scheduled vehicle arrives. Trucks picking up import containers may arrive later. "
        "Make sure the date is understood by your spreadsheet application as a date. "
        "Alternativelly, write it in YYYY-MM-DD format."
    ),
    "transportation_buffer": (
        "Additional outbound vehicle capacity as a fraction of the average inbound container volume. For example, "
        "0.2 allows up to 20% more TEU on the outbound journey compared to the inbound journey. The value must be greater than -1."
    ),
    "ramp_up_period": (
        "Period at the beginning of the scenario during which yard occupancy gradually increases and outbound "
        "transshipment volume is reduced. Enter its duration in days or a date after start_date marking its end. "
        "Use 0 for no ramp-up period."
    ),
    "ramp_down_period": (
        "Period at the end of the scenario during which inbound container volumes are scaled down. Enter its duration "
        "in days or a date before end_date marking its beginning. Use 0 for no ramp-down period."
    ),
    "conflowgen_version": (
        "ConFlowGen version that created this workbook. This information is ignored when the workbook is read."
    ),
}


def create_container_flow_properties_sheet(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    """Create the editable container flow properties and their explanations."""
    container_flow_generation_sheet = create_sheet(
        workbook, "Container flow generation", last_column="D"
    )
    container_flow_generation_properties = ContainerFlowGenerationManager().get_properties()
    assert set(container_flow_generation_properties) == set(
        CONTAINER_FLOW_PROPERTY_EXPLANATIONS
    ), "Every container flow generation property needs an explanation"

    container_flow_generation_sheet["B4"] = "Property"
    container_flow_generation_sheet["C4"] = "Value"
    container_flow_generation_sheet["D4"] = "Explanation"

    for cell_reference in ("B4", "C4", "D4"):
        container_flow_generation_sheet[cell_reference].font = openpyxl.styles.Font(
            bold=True
        )
    for row_index, (key, value) in enumerate(
        container_flow_generation_properties.items(),
        start=DEFAULT_ROW_OFFSET_OF_TABLE + 1,
    ):
        container_flow_generation_sheet[f"B{row_index}"] = key
        container_flow_generation_sheet[f"C{row_index}"] = value
        container_flow_generation_sheet[
            f"C{row_index}"
        ].protection = openpyxl.styles.Protection(locked=False)
        explanation_cell = container_flow_generation_sheet[f"D{row_index}"]
        explanation_cell.value = CONTAINER_FLOW_PROPERTY_EXPLANATIONS[key]
        explanation_cell.alignment = openpyxl.styles.Alignment(
            wrap_text=True, vertical="top"
        )
        container_flow_generation_sheet.row_dimensions[row_index].height = 30
    configure_editable_columns(container_flow_generation_sheet, 3, 3)
    container_flow_generation_sheet.column_dimensions["B"].width = 28
    container_flow_generation_sheet.column_dimensions["C"].width = 22
    container_flow_generation_sheet.column_dimensions["D"].width = 100
