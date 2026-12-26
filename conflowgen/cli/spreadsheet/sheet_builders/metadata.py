from __future__ import annotations

import openpyxl.workbook
import openpyxl.worksheet.worksheet

from conflowgen import metadata
from conflowgen.cli.spreadsheet.workbook_utils import create_sheet


def create_metadata_sheet(
    workbook: openpyxl.workbook.Workbook,
) -> openpyxl.worksheet.worksheet.Worksheet:
    """Append the worksheet describing the ConFlowGen package metadata."""
    metadata_sheet = create_sheet(workbook, "ConFlowGen metadata")
    metadata_sheet["B4"] = "Version"
    metadata_sheet["C4"] = metadata.__version__
    metadata_sheet["B5"] = "Description"
    metadata_sheet["C5"] = metadata.__description__
    return metadata_sheet
