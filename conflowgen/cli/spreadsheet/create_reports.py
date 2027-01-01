from __future__ import annotations

import os

from conflowgen.analyses import reports as analysis_reports
from conflowgen.comparisons import reports as comparison_reports
from conflowgen.previews import reports as preview_reports
from conflowgen.reporting.pdf_report_exporter import PdfReportExporter


def create_previews_pdf(
    to: str,
    overwrite: bool = False
) -> None:
    """
    Create the preview PDF for the currently selected database.

    Args:
        to: The destination of the preview PDF file. The file ending will be added automatically.
        overwrite: Whether to overwrite an existing preview.
    """
    file_path_without_ending = os.path.splitext(to)[0]

    output_path = file_path_without_ending + "_previews.pdf"
    print(f"Creating previews PDF: {output_path}")

    PdfReportExporter.export(
        preview_reports,
        output_path,
        title="ConFlowGen Previews",
        scenario_name=os.path.basename(file_path_without_ending),
        overwrite=overwrite,
    )


def create_analyses_pdf(
    to: str,
    overwrite: bool = False
) -> None:
    """
    Create the analysis PDF for the currently selected database.

    Args:
        to: The destination of the analysis PDF file. The file ending will be added automatically.
        overwrite: Whether to overwrite an existing analysis.
    """
    file_path_without_ending = os.path.splitext(to)[0]

    output_path = file_path_without_ending + "_analyses.pdf"
    print(f"Creating analyses PDF: {output_path}")

    PdfReportExporter.export(
        analysis_reports,
        output_path,
        title="ConFlowGen Analyses",
        scenario_name=os.path.basename(file_path_without_ending),
        overwrite=overwrite,
    )


def create_comparisons_pdf(
    to: str,
    overwrite: bool = False,
    *,
    scenario_name: str | None = None,
) -> None:
    """
    Create the comparison PDF for the currently selected, generated database.

    Args:
        to: The output path without a file extension. The suffix _comparisons.pdf is added automatically.
        overwrite: Whether to overwrite an existing comparison PDF.
        scenario_name: The scenario name displayed in the report.
    """
    output_path = to + "_comparisons.pdf"
    print(f"Creating comparisons PDF: {output_path}")

    PdfReportExporter.export(
        comparison_reports,
        output_path,
        title="ConFlowGen Comparisons",
        scenario_name=scenario_name or os.path.basename(to),
        overwrite=overwrite,
    )
