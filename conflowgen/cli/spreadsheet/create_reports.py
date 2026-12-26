from __future__ import annotations

import os
from urllib.parse import unquote, urlsplit

from conflowgen.analyses import reports as analysis_reports
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.database_connection.postgres_database_connection import (
    DATABASE_ISOLATION,
    SCHEMA_ISOLATION,
    PostgresConnectionConfig,
)
from conflowgen.domain_models.container import Container
from conflowgen.previews import reports as preview_reports
from conflowgen.reporting.pdf_report_exporter import PdfReportExporter


def create_previews_pdf(
    file_path_without_ending: str, overwrite: bool = False
) -> None:
    """Create the preview PDF for the currently selected database."""
    output_path = file_path_without_ending + "_previews.pdf"
    print(f"Creating previews PDF: {output_path}")
    PdfReportExporter().export(
        preview_reports,
        output_path,
        title="ConFlowGen Previews",
        scenario_name=os.path.basename(file_path_without_ending),
        overwrite=overwrite,
    )


def create_analyses_pdf(
    file_path_without_ending: str, overwrite: bool = False
) -> None:
    """Create the analysis PDF for the currently selected database."""
    output_path = file_path_without_ending + "_analyses.pdf"
    print(f"Creating analyses PDF: {output_path}")
    PdfReportExporter().export(
        analysis_reports,
        output_path,
        title="ConFlowGen Analyses",
        scenario_name=os.path.basename(file_path_without_ending),
        overwrite=overwrite,
    )


def _validate_report_selection(report: str) -> None:
    if report not in ("all", "previews", "analyses"):
        raise ValueError(f"Unknown report selection: {report}")


def _create_selected_reports(
    file_path_without_ending: str, report: str, overwrite: bool
) -> None:
    if report in ("all", "previews"):
        create_previews_pdf(file_path_without_ending, overwrite=overwrite)
    if report in ("all", "analyses"):
        if Container.select().count() == 0:
            print(
                "No generated container flow found. Generate a container flow "
                "before requesting analyses."
            )
            return
        create_analyses_pdf(file_path_without_ending, overwrite=overwrite)


def create_reports(
    source: str, report: str = "all", overwrite: bool = False
) -> None:
    """Open a SQLite path or PostgreSQL URL and create the requested PDF reports."""
    _validate_report_selection(report)
    if _is_postgresql_url(source):
        scenario_name, postgres_config = _get_postgres_scenario_and_config(source)
        print(f"Read PostgreSQL scenario {scenario_name} to create reports")
        database_chooser = DatabaseChooser(
            database=DatabaseChooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=postgres_config,
        )
        database_chooser.load_existing_postgresql_database(scenario_name)
    else:
        if not os.path.isfile(source):
            print(f"The file {source} does not exist!")
            return
        print(f"Read SQLite database at {source} to create reports")
        DatabaseChooser().load_existing_sqlite_database(source)
        file_path_without_ending = os.path.splitext(source)[0]
    file_path_without_ending = os.path.join(os.curdir, scenario_name)
    _create_selected_reports(file_path_without_ending, report, overwrite)


def _is_postgresql_url(source: str) -> bool:
    """Return whether a report source is a PostgreSQL connection URL."""
    return urlsplit(source).scheme in ("postgresql", "postgres")


def _get_postgres_scenario_and_config(
    postgres_url: str,
) -> tuple[str, PostgresConnectionConfig]:
    parsed_url = urlsplit(postgres_url)
    scenario_name = unquote(parsed_url.fragment)
    if scenario_name:
        isolation_mode = SCHEMA_ISOLATION
    else:
        scenario_name = unquote(parsed_url.path[1:])
        isolation_mode = DATABASE_ISOLATION
    if not scenario_name:
        raise ValueError(
            "The PostgreSQL URL must include a database name, with an optional "
            "#scenario fragment for schema isolation."
        )
    postgres_config = PostgresConnectionConfig.from_url(
        postgres_url, isolation_mode=isolation_mode
    )
    return scenario_name, postgres_config
