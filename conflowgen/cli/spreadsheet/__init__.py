"""Command-line entry point for the spreadsheet interface."""

import argparse
import os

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
from conflowgen.cli.spreadsheet.create_container_flow import create_container_flow
from conflowgen.cli.spreadsheet.create_input_spreadsheet import create_input_spreadsheet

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
]


def command_line_interface() -> None:
    parser = argparse.ArgumentParser(
        prog="ConFlowGen Spreadsheet Interface",
        description=(
            "The command line tool allows to create an XLSX file with all input "
            "distributions which the user can change and then read in again to "
            "create synthetic container flows."
        ),
    )
    parser.add_argument(
        "action",
        choices=["create_input_spreadsheet", "create_container_flow"],
        help="The action to perform",
    )
    parser.add_argument("filepath", help="The path to the XLSX file")
    parser.add_argument(
        "--overwrite",
        help="Whether existing files shall be overwritten",
        default=False,
        action="store_true",
    )
    args = parser.parse_args()
    filepath = os.path.abspath(os.path.join(os.curdir, args.filepath))
    if args.action == "create_input_spreadsheet":
        create_input_spreadsheet(filepath, args.overwrite)
    elif args.action == "create_container_flow":
        create_container_flow(filepath, args.overwrite)
    else:
        raise RuntimeError("Invalid action: {}".format(args.action))


if __name__ == "__main__":
    command_line_interface()
