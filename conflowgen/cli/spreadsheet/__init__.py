"""Command-line entry point for the spreadsheet interface."""

import argparse

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    SCHEDULED_VEHICLES_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.create_container_flow import (
    create_container_flow,
    create_previews,
)
from conflowgen.cli.spreadsheet.create_input_spreadsheet import create_input_spreadsheet
from conflowgen.cli.spreadsheet.create_reports import create_reports

__all__ = [
    "CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET",
    "CONTAINER_LENGTH_DISTRIBUTION_SHEET",
    "CONTAINER_WEIGHT_DISTRIBUTION_SHEET",
    "DEFAULT_ROW_OFFSET_OF_TABLE",
    "MODE_OF_TRANSPORT_DISTRIBUTION_SHEET",
    "SCHEDULED_VEHICLES_SHEET",
    "STORAGE_REQUIREMENT_DISTRIBUTION_SHEET",
    "TRUCK_ARRIVAL_DISTRIBUTION_SHEET",
    "command_line_interface",
    "create_container_flow",
    "create_input_spreadsheet",
    "create_previews",
    "create_reports",
]


def command_line_interface() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "ConFlowGen Spreadsheet Interface -- "
            "the command line tool allows to create an XLSX file with all input "
            "distributions which the user can change and then read in again to "
            "create synthetic container flows and PDF reports."
        ),
    )
    parser.add_argument(
        "action",
        choices=[
            "create_input_spreadsheet",
            "create_previews",
            "create_container_flow",
            "create_reports",
        ],
        help="The action to perform",
    )
    parser.add_argument(
        "filepath",
        help="The XLSX/SQLite path or PostgreSQL URL",
    )
    parser.add_argument(
        "--overwrite",
        help="Whether existing files shall be overwritten",
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--reports",
        help="Whether an analysis PDF shall be created after generation",
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--report",
        help="The reports to create from an existing database",
        choices=["all", "previews", "analyses"],
        default="all",
    )
    args = parser.parse_args()
    if args.action == "create_input_spreadsheet":
        create_input_spreadsheet(args.filepath, args.overwrite)
    elif args.action == "create_previews":
        create_previews(args.filepath, args.overwrite)
    elif args.action == "create_container_flow":
        create_container_flow(args.filepath, args.overwrite, args.reports)
    elif args.action == "create_reports":
        create_reports(args.filepath, args.report, args.overwrite)
    else:
        raise RuntimeError(f"Invalid action: {args.action}")


if __name__ == "__main__":
    command_line_interface()
