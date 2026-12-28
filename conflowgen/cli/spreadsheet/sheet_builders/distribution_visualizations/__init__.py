from __future__ import annotations

import openpyxl.workbook

from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    CHART_DATA_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.dwell_time import (
    add_dwell_time_visualization,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.standard_charts import (
    add_standard_distribution_visualizations,
)

__all__ = ["add_distribution_visualizations"]


def add_distribution_visualizations(workbook: openpyxl.workbook.Workbook) -> None:
    """Add native Excel visualizations for all input distribution sheets."""
    helper_sheet = workbook.create_sheet(CHART_DATA_SHEET)
    add_standard_distribution_visualizations(workbook)
    add_dwell_time_visualization(workbook)

    helper_sheet.sheet_state = "veryHidden"
    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
