from __future__ import annotations

import os

from conflowgen.analyses import reports as analysis_reports
from conflowgen.cli.spreadsheet.database_connector import connect_to_existing_database
from conflowgen.domain_models.container import Container
from conflowgen.previews import reports as preview_reports
from conflowgen.reporting.pdf_report_exporter import PdfReportExporter


def create_previews_pdf(
    to: str,
    overwrite: bool = False
) -> None:
    """
    Create the preview PDF for the currently selected database.

    Args:
        source: The path to the XLSX file without the file ending.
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
    source: str,
    to: str | None = None,
    overwrite: bool = False
) -> None:
    """
    Create the analysis PDF for the currently selected database.

    Args:
        source: The path to the ConFlowGen data, e.g., the filepath to the SQLite database or the PostgreSQL database.
        overwrite: Whether to overwrite an existing analysis.
    """
    try:
        connected_database = connect_to_existing_database(source)
    except FileNotFoundError as error:
        print(error)
        return    try:
        connected_database = connect_to_existing_database(source)
    except FileNotFoundError as error:
        print(error)
        return
    output_path = file_path_without_ending + "_analyses.pdf"
    print(f"Creating analyses PDF: {output_path}")
    PdfReportExporter.export(
        analysis_reports,
        output_path,
        title="ConFlowGen Analyses",
        scenario_name=os.path.basename(file_path_without_ending),
        overwrite=overwrite,
    )
