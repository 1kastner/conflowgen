"""
The command line tool allows to create an XLSX file with all input distributions
which the user can change and then read in again to create synthetic container flows.
"""
from __future__ import annotations

import argparse
import datetime
import os
import typing

import openpyxl.styles
import openpyxl.workbook
import openpyxl.worksheet.worksheet
from conflowgen import metadata
from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.container_length_distribution_manager import (
    ContainerLengthDistributionManager,
)
from conflowgen.api.container_weight_distribution_manager import (
    ContainerWeightDistributionManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.api.export_container_flow_manager import ExportContainerFlowManager
from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
)
from conflowgen.api.storage_requirement_distribution_manager import (
    StorageRequirementDistributionManager,
)
from conflowgen.api.truck_arrival_distribution_manager import (
    TruckArrivalDistributionManager,
)

DEFAULT_ROW_OFFSET_OF_TABLE = 4
CONTAINER_LENGTH_DISTRIBUTION_SHEET = "Container Length Distribution"
CONTAINER_WEIGHT_DISTRIBUTION_SHEET = "Container Weight Distribution"
STORAGE_REQUIREMENT_DISTRIBUTION_SHEET = "Storage Requirement Dist."
MODE_OF_TRANSPORT_DISTRIBUTION_SHEET = "Mode of Transport Distribution"
TRUCK_ARRIVAL_DISTRIBUTION_SHEET = "Truck Arrival Distribution"
CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET = "Dwell Time Distribution"


def _create_sheet(
    workbook: openpyxl.workbook.Workbook,
    title: str,
    index: int | None = None,
    last_column: str = "C",
) -> openpyxl.worksheet.worksheet.Worksheet:
    sheet = workbook.create_sheet(title, index)
    sheet["B2"] = title
    sheet["B2"].font = openpyxl.styles.Font(bold=True)
    sheet["B2"].alignment = openpyxl.styles.Alignment(horizontal="center")
    sheet.merge_cells(f"B2:{last_column}2")
    return sheet


def _write_table(
    sheet: openpyxl.worksheet.worksheet.Worksheet,
    headers: list[str],
    rows: typing.Iterable[typing.Sequence[typing.Any]],
) -> None:
    for column_index, header in enumerate(headers, start=2):
        sheet.cell(
            row=DEFAULT_ROW_OFFSET_OF_TABLE - 1,
            column=column_index,
            value=header,
        )
    for row_index, row in enumerate(rows, start=DEFAULT_ROW_OFFSET_OF_TABLE):
        for column_index, value in enumerate(row, start=2):
            sheet.cell(row=row_index, column=column_index, value=value)


def _read_table_rows(
    sheet: openpyxl.worksheet.worksheet.Worksheet, column_count: int
) -> typing.Iterator[tuple[typing.Any, ...]]:
    for row in sheet.iter_rows(
        min_row=DEFAULT_ROW_OFFSET_OF_TABLE,
        min_col=2,
        max_col=column_count + 1,
        values_only=True,
    ):
        if any(value is not None for value in row):
            yield row


def create_input_spreadsheet(file_path: str, overwrite: bool) -> None:
    """
    file_path: The path to the XLSX file to create
    """
    print(f"Create XLSX file at {file_path}")
    if os.path.isfile(file_path):
        if not overwrite:
            print(f"The file {file_path} already exists!")
            return
        print(f"The file {file_path} will be overwritten")

    workbook = openpyxl.Workbook()

    # Add initial page with hints, add protected cells, add visuals

    metadata_sheet = _create_sheet(workbook, "ConFlowGen metadata", 0)
    metadata_sheet["B4"] = "Version"
    metadata_sheet["C4"] = metadata.__version__
    metadata_sheet["B5"] = "Description"
    metadata_sheet["C5"] = metadata.__description__

    DatabaseChooser().create_new_sqlite_database(":memory:")

    container_flow_generation_sheet = _create_sheet(workbook, "Container flow generation")
    container_flow_generation_properties = ContainerFlowGenerationManager().get_properties()
    for i, (key, value) in enumerate(container_flow_generation_properties.items()):
        row_index = i + DEFAULT_ROW_OFFSET_OF_TABLE
        container_flow_generation_sheet["B" + str(row_index)] = key
        container_flow_generation_sheet["C" + str(row_index)] = value

    length_distribution_sheet = _create_sheet(
        workbook, CONTAINER_LENGTH_DISTRIBUTION_SHEET
    )
    container_length_distribution = ContainerLengthDistributionManager().get_container_length_distribution()
    _write_table(
        length_distribution_sheet,
        ["Container length", "Fraction"],
        [
            (str(container_length), proportion)
            for container_length, proportion in container_length_distribution.items()
        ],
    )

    weight_distribution_sheet = _create_sheet(
        workbook, CONTAINER_WEIGHT_DISTRIBUTION_SHEET, last_column="D"
    )
    weight_distribution = ContainerWeightDistributionManager().get_container_weight_distribution()
    _write_table(
        weight_distribution_sheet,
        ["Container length", "Weight category", "Fraction"],
        [
            (str(container_length), weight_category, proportion)
            for container_length, weights in weight_distribution.items()
            for weight_category, proportion in weights.items()
        ],
    )

    storage_requirement_sheet = _create_sheet(
        workbook, STORAGE_REQUIREMENT_DISTRIBUTION_SHEET, last_column="D"
    )
    storage_requirement_distribution = (
        StorageRequirementDistributionManager().get_storage_requirement_distribution()
    )
    _write_table(
        storage_requirement_sheet,
        ["Container length", "Storage requirement", "Fraction"],
        [
            (str(container_length), str(storage_requirement), proportion)
            for container_length, requirements in storage_requirement_distribution.items()
            for storage_requirement, proportion in requirements.items()
        ],
    )

    mode_of_transport_sheet = _create_sheet(
        workbook, MODE_OF_TRANSPORT_DISTRIBUTION_SHEET, last_column="D"
    )
    mode_of_transport_distribution = (
        ModeOfTransportDistributionManager().get_mode_of_transport_distribution()
    )
    _write_table(
        mode_of_transport_sheet,
        ["Delivered by", "Picked up by", "Fraction"],
        [
            (str(delivered_by), str(picked_up_by), proportion)
            for delivered_by, destinations in mode_of_transport_distribution.items()
            for picked_up_by, proportion in destinations.items()
        ],
    )

    truck_arrival_sheet = _create_sheet(
        workbook, TRUCK_ARRIVAL_DISTRIBUTION_SHEET
    )
    truck_arrival_distribution = (
        TruckArrivalDistributionManager().get_truck_arrival_distribution()
    )
    _write_table(
        truck_arrival_sheet,
        ["Hour in week", "Fraction"],
        list(truck_arrival_distribution.items()),
    )

    dwell_time_sheet = _create_sheet(
        workbook, CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET, last_column="I"
    )
    dwell_time_distribution = (
        ContainerDwellTimeDistributionManager().get_container_dwell_time_distribution()
    )
    _write_table(
        dwell_time_sheet,
        [
            "Delivered by",
            "Picked up by",
            "Storage requirement",
            "Distribution",
            "Average hours",
            "Variance",
            "Minimum hours",
            "Maximum hours",
        ],
        [
            (
                str(delivered_by),
                str(picked_up_by),
                str(storage_requirement),
                distribution.__class__.short_name,
                distribution.average,
                getattr(distribution, "variance", None),
                distribution.minimum,
                distribution.maximum,
            )
            for delivered_by, picked_up_distribution in dwell_time_distribution.items()
            for picked_up_by, requirements in picked_up_distribution.items()
            for storage_requirement, distribution in requirements.items()
        ],
    )

    del workbook["Sheet"]  # the default sheet we haven't used
    for sheet in workbook:
        for column in "ABCDEFGHI":
            sheet.column_dimensions[column].width = 20

    workbook.active = metadata_sheet
    workbook.save(file_path)


def create_container_flow(file_path: str, overwrite: bool):
    """
    file_path: The path to the XLSX file to read in
    """
    print(f"Read XLSX file at {file_path} to create container flows")

    if not os.path.isfile(file_path):
        print(f"The file {file_path} does not exists!")
        return

    workbook = openpyxl.load_workbook(file_path)

    # Add validation check

    file_path_without_ending = ".".join(file_path.split(".")[:-1])

    path_to_sqlite_file = os.path.join(
        os.path.dirname(file_path),
        file_path_without_ending + ".sqlite"
    )
    if os.path.isfile(path_to_sqlite_file):
        if not overwrite:
            print(f"The file {path_to_sqlite_file} already exists!")
            return
        print(f"The file {path_to_sqlite_file} will be overwritten")

    DatabaseChooser().create_new_sqlite_database(
        path_to_sqlite_file,
        overwrite=overwrite
    )
    print(f"Create container flow database: {path_to_sqlite_file}")

    container_flow_generation_manager = ContainerFlowGenerationManager()

    container_flow_generation_sheet = workbook["Container flow generation"]
    container_flow_generation_properties = {}
    for row_index in range(DEFAULT_ROW_OFFSET_OF_TABLE, container_flow_generation_sheet.max_row + 1):
        key = container_flow_generation_sheet["B" + str(row_index)].value
        value = container_flow_generation_sheet["C" + str(row_index)].value
        if key in [
            "conflowgen_version"
        ]:  # some information can be ignored
            continue
        container_flow_generation_properties[key] = value
    print(f"Parsed container flow generation properties: {container_flow_generation_properties}")
    if not container_flow_generation_properties["end_date"]:
        container_flow_generation_properties["end_date"] = datetime.datetime.now()
    if not container_flow_generation_properties["start_date"]:
        container_flow_generation_properties["start_date"] = (
                container_flow_generation_properties["end_date"] - datetime.timedelta(days=21)
        )
    print(f"Updated container flow generation properties: {container_flow_generation_properties} (start and end date "
          "must be set)")
    container_flow_generation_manager.set_properties(**container_flow_generation_properties)
    print(f"Set container flow generation properties: {container_flow_generation_manager.get_properties()}")

    length_distribution_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    container_length_distribution = {
        container_length: proportion
        for container_length, proportion in _read_table_rows(
            length_distribution_sheet, 2
        )
    }
    print(f"Parsed container length distribution: {container_length_distribution}")
    container_length_distribution_manager = ContainerLengthDistributionManager()
    container_length_distribution_manager.set_container_length_distribution(container_length_distribution)
    print(f"Set container length distribution: "
          f"{container_length_distribution_manager.get_container_length_distribution()}")

    if CONTAINER_WEIGHT_DISTRIBUTION_SHEET in workbook.sheetnames:
        weight_distribution_sheet = workbook[CONTAINER_WEIGHT_DISTRIBUTION_SHEET]
        container_weight_distribution = {}
        for container_length, weight_category, proportion in _read_table_rows(
            weight_distribution_sheet, 3
        ):
            container_weight_distribution.setdefault(container_length, {})[
                weight_category
            ] = proportion
        print(f"Parsed container weight distribution: {container_weight_distribution}")
        container_weight_distribution_manager = ContainerWeightDistributionManager()
        container_weight_distribution_manager.set_container_weight_distribution(
            container_weight_distribution
        )

    if STORAGE_REQUIREMENT_DISTRIBUTION_SHEET in workbook.sheetnames:
        storage_requirement_sheet = workbook[STORAGE_REQUIREMENT_DISTRIBUTION_SHEET]
        storage_requirement_distribution = {}
        for container_length, storage_requirement, proportion in _read_table_rows(
            storage_requirement_sheet, 3
        ):
            storage_requirement_distribution.setdefault(container_length, {})[
                storage_requirement
            ] = proportion
        print(
            f"Parsed storage requirement distribution: {storage_requirement_distribution}"
        )
        storage_requirement_distribution_manager = (
            StorageRequirementDistributionManager()
        )
        storage_requirement_distribution_manager.set_storage_requirement_distribution(
            storage_requirement_distribution
        )

    if MODE_OF_TRANSPORT_DISTRIBUTION_SHEET in workbook.sheetnames:
        mode_of_transport_sheet = workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
        mode_of_transport_distribution = {}
        for delivered_by, picked_up_by, proportion in _read_table_rows(
            mode_of_transport_sheet, 3
        ):
            mode_of_transport_distribution.setdefault(delivered_by, {})[
                picked_up_by
            ] = proportion
        print(
            f"Parsed mode of transport distribution: {mode_of_transport_distribution}"
        )
        mode_of_transport_distribution_manager = (
            ModeOfTransportDistributionManager()
        )
        mode_of_transport_distribution_manager.set_mode_of_transport_distribution(
            mode_of_transport_distribution
        )

    if TRUCK_ARRIVAL_DISTRIBUTION_SHEET in workbook.sheetnames:
        truck_arrival_sheet = workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]
        truck_arrival_distribution = dict(_read_table_rows(truck_arrival_sheet, 2))
        print(f"Parsed truck arrival distribution: {truck_arrival_distribution}")
        truck_arrival_distribution_manager = TruckArrivalDistributionManager()
        truck_arrival_distribution_manager.set_truck_arrival_distribution(
            truck_arrival_distribution
        )

    if CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET in workbook.sheetnames:
        dwell_time_sheet = workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
        dwell_time_distribution = {}
        for (
            delivered_by,
            picked_up_by,
            storage_requirement,
            distribution_name,
            average,
            variance,
            minimum,
            maximum,
        ) in _read_table_rows(dwell_time_sheet, 8):
            dwell_time_distribution.setdefault(delivered_by, {}).setdefault(
                picked_up_by, {}
            )[storage_requirement] = {
                "distribution_name": distribution_name,
                "average_number_of_hours": average,
                "variance": variance,
                "minimum_number_of_hours": minimum,
                "maximum_number_of_hours": maximum,
            }
        print(f"Parsed dwell time distribution: {dwell_time_distribution}")
        dwell_time_distribution_manager = ContainerDwellTimeDistributionManager()
        dwell_time_distribution_manager.set_container_dwell_time_distribution(
            dwell_time_distribution
        )

    print("Generating container flow data...")
    container_flow_generation_manager.generate()

    print("Exporting container flow data to CSV...")
    path_to_export_folder = os.path.dirname(file_path_without_ending)
    ExportContainerFlowManager().export(
        folder_name=file_path_without_ending + "_CSV_Export",
        path_to_export_folder=path_to_export_folder,
        overwrite=overwrite,
    )
    print("Creating container flow data has finished!")


def command_line_interface():
    parser = argparse.ArgumentParser(
        prog="ConFlowGen Spreadsheet Interface",
        description=(
            "The command line tool allows to create an XLSX file with all input distributions "
            "which the user can change and then read in again to create synthetic container flows."
        ),
    )
    valid_actions = [
        "create_input_spreadsheet",
        "create_container_flow"
    ]
    parser.add_argument(
        "action",
        choices=valid_actions,
        help="The action to perform",
    )
    parser.add_argument(
        "filepath",
        help="The path to the XLSX file",
    )
    parser.add_argument(
        "--overwrite",
        help="Whether existing files shall be overwritten",
        default=False,
        action="store_true",
    )
    args = parser.parse_args()
    filepath = os.path.abspath(os.path.join(
        os.curdir,
        args.filepath
    ))
    if args.action == "create_input_spreadsheet":
        create_input_spreadsheet(filepath, args.overwrite)
    elif args.action == "create_container_flow":
        create_container_flow(filepath, args.overwrite)


if __name__ == "__main__":
    command_line_interface()
