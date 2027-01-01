"""Command-line entry point for the spreadsheet interface."""

import argparse

from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    DEFAULT_ROW_OFFSET_OF_TABLE,
    EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    SCHEDULED_VEHICLES_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.create_container_flow import (
    create_analyses,
    create_comparisons,
    create_container_flow,
    create_previews,
)
from conflowgen.cli.spreadsheet.create_input_spreadsheet import create_input_spreadsheet

__all__ = [
    "CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET",
    "CONTAINER_LENGTH_DISTRIBUTION_SHEET",
    "CONTAINER_WEIGHT_DISTRIBUTION_SHEET",
    "DEFAULT_ROW_OFFSET_OF_TABLE",
    "EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET",
    "MODE_OF_TRANSPORT_DISTRIBUTION_SHEET",
    "SCHEDULED_VEHICLES_SHEET",
    "STORAGE_REQUIREMENT_DISTRIBUTION_SHEET",
    "TRUCK_ARRIVAL_DISTRIBUTION_SHEET",
    "command_line_interface",
    "create_analyses",
    "create_comparisons",
    "create_container_flow",
    "create_input_spreadsheet",
    "create_previews",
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
            "create_analyses",
            "create_comparisons",
        ],
        help="The action to perform",
    )
    parser.add_argument(
        "source",
        help="The path (e.g., XLSX/SQLite filepath or PostgreSQL URL) to take as input for the action.",
    )
    parser.add_argument(
        "to",
        help=(
            "The path (e.g., XLSX/SQLite path or PostgreSQL URL) where the results of the action shall be stored. "
            "For create_comparisons, specify the PDF output base path. "
            "If omitted, the source path will be used as destination and SQLite will be used as the default backend."
        ),
        nargs="?",
        default=None,
    )
    parser.add_argument(
        "--overwrite",
        help="Whether existing files shall be overwritten",
        default=False,
        action="store_true",
    )
    parser.add_argument(
        "--analyses",
        help="Whether an analysis PDF shall be created after generation",
        default=False,
        action="store_true",
    )
    args = parser.parse_args()
    if args.action == "create_input_spreadsheet":
        create_input_spreadsheet(args.source, args.overwrite)
    elif args.action == "create_previews":
        create_previews(args.source, args.to, args.overwrite)
    elif args.action == "create_container_flow":
        create_container_flow(args.source, args.to, args.overwrite, args.analyses)
    elif args.action == "create_analyses":
        create_analyses(args.source, args.to, args.overwrite)
    elif args.action == "create_comparisons":
        create_comparisons(args.source, args.to, args.overwrite)
    else:
        raise RuntimeError(f"Invalid action: {args.action}")


if __name__ == "__main__":
    command_line_interface()
