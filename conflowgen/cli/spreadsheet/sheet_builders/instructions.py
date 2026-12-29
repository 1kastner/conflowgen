from __future__ import annotations

import openpyxl.styles
import openpyxl.workbook
import openpyxl.worksheet.worksheet

from conflowgen.cli.spreadsheet.workbook_utils import create_sheet

INSTRUCTIONS_SHEET = "How to use"

_INSTRUCTION_ROWS = [
    ("1. Configure the container flow", "heading"),
    (
        (
            "Open the tab 'Container flow generation' and set the scenario name, start and end dates, transportation buffer, "
            "and optional ramp-up/ramp-down periods. The Explanation column describes every property and its accepted "
            "input formats."
        ),
        "text",
    ),
    ("2. Review the input distributions", "heading"),
    (
        (
            "Edit the distribution tables for container lengths, weights, storage requirements, transport modes, "
            "truck arrivals, and container dwell times. Each sheet contains a visualization. The dwell-time chart can be "
            "adjusted with the three dropdown selectors next to it. Percentage checks and their inputs share colors; "
            "protected cells are gray unless another color takes priority."
        ),
        "text",
    ),
    ("3. Define scheduled vehicles", "heading"),
    (
        (
            "In the tab 'Scheduled Vehicles', enter one row for each destination of a service and repeat the service details. "
            "Destination percentages of a service must sum to 100%. Arrival intervals are in days; use -1 for a one-time "
            "arrival. Supported scheduled vehicle types are 'train', 'barge', 'feeder', and 'deep_sea_vessel'."
        ),
        "text",
    ),
    (
        "Trucks are not scheduled in this worksheet. Their arrivals are controlled by the truck arrival distribution.",
        "text",
    ),
    ("4. Save the workbook and optionally run previews", "heading"),
    (
        (
            "Save your changes, close the workbook, and run the following command from the directory containing it. "
            "Replace the example filename with your filename. "
            "The optional --overwrite flag allows overwriting existing previews."
        ),
        "text",
    ),
    (
        "conflowgen create_previews SpreadsheetInterface.xlsx",
        "command",
    ),
    (
        (
            "This optional step prepares SpreadsheetInterface.sqlite and creates SpreadsheetInterface_previews.pdf "
            "without generating any containers yet - a step that is sometimes time-consuming. "
            "Please have a close look at the previews before starting the generation process. "
            "Run create_previews again with the flag '--overwrite' when you want to refresh the scenario and previews."
        ),
        "text",
    ),
    ("5. Generate the container flow and analyses", "heading"),
    (
        "conflowgen create_container_flow SpreadsheetInterface.xlsx --analyses",
        "command",
    ),
    (
        (
            "This prepares the scenario from the workbook, generates the container flow, and writes the CSV export. "
            "The --analyses option also creates SpreadsheetInterface_analyses.pdf after generation. Previews are "
            "optional. Use --overwrite to replace existing generated outputs."
        ),
        "text",
    ),
    ("6. Recreate analyses without re-generating container flows", "heading"),
    (
        "To recreate the analysis PDF from saved results without generating the container flow again, run:",
        "text",
    ),
    (
        "conflowgen create_analyses SpreadsheetInterface.sqlite",
        "command",
    ),
    (
        (
            "This reads the existing SQLite database and creates SpreadsheetInterface_analyses.pdf without generating "
            "new containers. PostgreSQL connection URLs are also supported; see the README for the schema and database "
            "URL forms. PDF reports require Pandoc and Chrome/Chromium to be installed. If necessary, install Chrome with "
            "'plotly_get_chrome -y'."
        ),
        "text",
    ),
    ("Further information", "heading"),
    (
        "Further information is available at https://github.com/1kastner/conflowgen/blob/main/examples/Spreadsheet_Interface/Readme.md.",
        "text",
    ),
]


def create_instructions_sheet(
    workbook: openpyxl.workbook.Workbook,
) -> openpyxl.worksheet.worksheet.Worksheet:
    """
    Create the introductory worksheet that explains the spreadsheet workflow.
    """
    sheet = create_sheet(workbook, INSTRUCTIONS_SHEET, index=0, last_column="H")
    sheet.sheet_view.showGridLines = False
    for row_index, (text, style) in enumerate(_INSTRUCTION_ROWS, start=4):
        sheet.merge_cells(
            start_row=row_index, start_column=2, end_row=row_index, end_column=8
        )
        cell = sheet.cell(row=row_index, column=2, value=text)
        cell.alignment = openpyxl.styles.Alignment(
            wrap_text=True, vertical="center"
        )
        if style == "heading":
            cell.font = openpyxl.styles.Font(bold=True, size=12, color="1F4E78")
            sheet.row_dimensions[row_index].height = 24
        elif style == "command":
            cell.font = openpyxl.styles.Font(name="Consolas", size=10)
            cell.fill = openpyxl.styles.PatternFill(
                fill_type="solid", fgColor="D9EAF7"
            )
            sheet.row_dimensions[row_index].height = 24
        else:
            sheet.row_dimensions[row_index].height = max(
                30, 15 * (len(text) // 110 + 1)
            )
    return sheet
