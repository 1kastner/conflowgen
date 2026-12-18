"""
The command line tool allows to create an XLSX file with all input distributions
which the user can change and then read in again to create synthetic container flows.
"""
from __future__ import annotations

import argparse
import datetime
import math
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
from conflowgen.api.port_call_manager import PortCallManager
from conflowgen.api.storage_requirement_distribution_manager import (
    StorageRequirementDistributionManager,
)
from conflowgen.api.truck_arrival_distribution_manager import (
    TruckArrivalDistributionManager,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule

DEFAULT_ROW_OFFSET_OF_TABLE = 4
CONTAINER_LENGTH_DISTRIBUTION_SHEET = "Container Length Distribution"
CONTAINER_WEIGHT_DISTRIBUTION_SHEET = "Container Weight Distribution"
STORAGE_REQUIREMENT_DISTRIBUTION_SHEET = "Storage Requirement Dist."
MODE_OF_TRANSPORT_DISTRIBUTION_SHEET = "Mode of Transport Distribution"
TRUCK_ARRIVAL_DISTRIBUTION_SHEET = "Truck Arrival Distribution"
CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET = "Dwell Time Distribution"
SCHEDULED_VEHICLES_SHEET = "Scheduled Vehicles"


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


def _parse_required_date(value: typing.Any, row_number: int) -> datetime.date:
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(
                f"Invalid arrival date in row {row_number}: {value!r}"
            ) from error
    raise ValueError(f"Missing or invalid arrival date in row {row_number}: {value!r}")


def _parse_required_time(value: typing.Any, row_number: int) -> datetime.time:
    if isinstance(value, datetime.datetime):
        return value.time()
    if isinstance(value, datetime.time):
        return value
    if isinstance(value, str):
        try:
            return datetime.time.fromisoformat(value)
        except ValueError as error:
            raise ValueError(
                f"Invalid arrival time in row {row_number}: {value!r}"
            ) from error
    raise ValueError(f"Missing or invalid arrival time in row {row_number}: {value!r}")


def _parse_required_integer(
    value: typing.Any, field_name: str, row_number: int
) -> int:
    if isinstance(value, bool):
        raise TypeError(f"Invalid {field_name} in row {row_number}: {value!r}")
    try:
        numeric_value = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Missing or invalid {field_name} in row {row_number}: {value!r}"
        ) from error
    if not math.isfinite(numeric_value) or not numeric_value.is_integer():
        raise ValueError(f"Invalid {field_name} in row {row_number}: {value!r}")
    return int(numeric_value)


def _add_scheduled_vehicles(workbook: openpyxl.workbook.Workbook) -> None:
    if SCHEDULED_VEHICLES_SHEET not in workbook.sheetnames:
        return

    vehicle_sheet = workbook[SCHEDULED_VEHICLES_SHEET]
    services: dict[
        tuple[ModeOfTransport, str],
        dict[str, typing.Any],
    ] = {}

    for row_number, row in enumerate(
        _read_table_rows(vehicle_sheet, 9), start=DEFAULT_ROW_OFFSET_OF_TABLE
    ):
        (
            raw_vehicle_type,
            service_name,
            raw_arrival_date,
            raw_arrival_time,
            raw_capacity,
            raw_inbound_volume,
            raw_arrival_interval,
            destination_name,
            raw_destination_fraction,
        ) = row

        try:
            vehicle_type = ModeOfTransport(raw_vehicle_type)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"Invalid vehicle type in row {row_number}: {raw_vehicle_type!r} in table {SCHEDULED_VEHICLES_SHEET}"
            ) from error
        if vehicle_type not in ModeOfTransport.get_scheduled_vehicles():
            raise ValueError(
                f"Vehicle type {vehicle_type} in row {row_number} cannot be added "
                "through PortCallManager"
            )

        if not isinstance(service_name, str) or not service_name.strip():
            raise ValueError(
                f"Missing or invalid service name in row {row_number}: {service_name!r} in table {SCHEDULED_VEHICLES_SHEET}"
            )

        service_properties = (
            _parse_required_date(raw_arrival_date, row_number),
            _parse_required_time(raw_arrival_time, row_number),
            _parse_required_integer(raw_capacity, "capacity", row_number),
            _parse_required_integer(raw_inbound_volume, "inbound volume", row_number),
            _parse_required_integer(
                raw_arrival_interval, "arrival interval", row_number
            ),
        )
        if service_properties[4] == 0 or service_properties[4] < -1:
            raise ValueError(
                f"Invalid arrival interval in row {row_number}: {service_properties[4]}"
            )

        service_key = (vehicle_type, service_name)
        service = services.setdefault(
            service_key,
            {
                "properties": service_properties,
                "destinations": [],
                "has_empty_destination_row": False,
            },
        )
        if service["properties"] != service_properties:
            raise ValueError(
                f"Service details differ between rows for '{service_name}' "
                f"({vehicle_type}) at row {row_number} in table {SCHEDULED_VEHICLES_SHEET}"
            )

        if destination_name is None and raw_destination_fraction is None:
            if service["destinations"] or service["has_empty_destination_row"]:
                raise ValueError(
                    f"Invalid empty destination entry for '{service_name}' "
                    f"({vehicle_type}) in row {row_number} in table {SCHEDULED_VEHICLES_SHEET}"
                )
            service["has_empty_destination_row"] = True
            continue
        if (
            service["has_empty_destination_row"]
            or not isinstance(destination_name, str)
            or not destination_name.strip()
            or raw_destination_fraction is None
            or isinstance(raw_destination_fraction, bool)
        ):
            raise ValueError(
                f"Missing or invalid destination and fraction in row {row_number} in table {SCHEDULED_VEHICLES_SHEET}"
            )
        try:
            destination_fraction = float(raw_destination_fraction)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"Invalid destination fraction in row {row_number}: "
                f"{raw_destination_fraction!r} in table {SCHEDULED_VEHICLES_SHEET}"
            ) from error
        if (
            not math.isfinite(destination_fraction)
            or not 0 < destination_fraction < 1
        ):
            raise ValueError(
                f"Invalid destination fraction in row {row_number}: "
                f"{raw_destination_fraction!r} in table {SCHEDULED_VEHICLES_SHEET}"
            )
        if any(
            name == destination_name for name, _ in service["destinations"]
        ):
            raise ValueError(
                f"Duplicate destination '{destination_name}' for '{service_name}' "
                f"({vehicle_type}) in table {SCHEDULED_VEHICLES_SHEET}"
            )
        service["destinations"].append((destination_name, destination_fraction))

    port_call_manager = PortCallManager()
    for (vehicle_type, service_name), service in services.items():
        arrival_date, arrival_time, capacity, inbound_volume, arrival_interval = (
            service["properties"]
        )
        destinations = service["destinations"]
        if destinations and not math.isclose(
            sum(fraction for _, fraction in destinations), 1
        ):
            raise ValueError(
                f"Destination fractions for '{service_name}' ({vehicle_type}) "
                "must sum to 1"
            )
        print(f"Add a {vehicle_type} service called '{service_name}' first arriving on {arrival_date} (" \
        f"then calling again every {vehicle_arrives_every_k_days} days) with a TEU capacity of {average_vehicle_capacity} " \
        f"and an inbound container volume of {average_inbound_container_volume}.")
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=vehicle_type,
            service_name=service_name,
            vehicle_arrives_at=arrival_date,
            vehicle_arrives_at_time=arrival_time,
            average_vehicle_capacity=capacity,
            average_inbound_container_volume=inbound_volume,
            next_destinations=destinations or None,
            vehicle_arrives_every_k_days=arrival_interval,
        )


def _add_example_vehicles() -> None:
    example_vehicles = [
        (
            ModeOfTransport.deep_sea_vessel,
            "Example deep-sea service",
            12000,
            1200,
            7,
        ),
        (ModeOfTransport.feeder, "Example feeder service", 800, 500, 7),
        (ModeOfTransport.barge, "Example barge service", 150, 75, 7),
        (ModeOfTransport.train, "Example train service 1", 90, 75, 7),
        (ModeOfTransport.train, "Example train service 2", 70, 70, 7),
    ]
    arrival_date = datetime.date.today()
    port_call_manager = PortCallManager()
    for index, (
        vehicle_type,
        service_name,
        capacity,
        inbound_volume,
        interval,
    ) in enumerate(example_vehicles):
        port_call_manager.add_service_that_calls_terminal(
            vehicle_type=vehicle_type,
            service_name=service_name,
            vehicle_arrives_at=arrival_date,
            vehicle_arrives_at_time=datetime.time(hour=6 + index * 3),
            average_vehicle_capacity=capacity,
            average_inbound_container_volume=inbound_volume,
            vehicle_arrives_every_k_days=interval,
        )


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
    _add_example_vehicles()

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

    vehicle_schedule_sheet = _create_sheet(
        workbook, SCHEDULED_VEHICLES_SHEET, last_column="J"
    )
    vehicle_schedule_rows = []
    for schedule in Schedule.select().order_by(Schedule.id):
        destinations = list(
            Destination.select()
            .where(Destination.belongs_to_schedule == schedule)
            .order_by(Destination.sequence_id)
        )
        destination_rows = (
            [(destination.destination_name, destination.fraction) for destination in destinations]
            if destinations
            else [(None, None)]
        )
        vehicle_schedule_rows.extend(
            (
                schedule.vehicle_type.value,
                schedule.service_name,
                schedule.vehicle_arrives_at,
                schedule.vehicle_arrives_at_time,
                schedule.average_vehicle_capacity,
                schedule.average_inbound_container_volume,
                schedule.vehicle_arrives_every_k_days,
                destination_name,
                destination_fraction,
            )
            for destination_name, destination_fraction in destination_rows
        )
    _write_table(
        vehicle_schedule_sheet,
        [
            "Vehicle type",
            "Service name",
            "Arrival date",
            "Arrival time",
            "Capacity (TEU)",
            "Inbound volume (TEU)",
            "Arrival interval (days)",
            "Next destination",
            "Destination fraction",
        ],
        vehicle_schedule_rows,
    )

    del workbook["Sheet"]  # the default sheet we haven't used
    for sheet in workbook:
        for column in "ABCDEFGHIJ":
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

    _add_scheduled_vehicles(workbook)
    workbook.close()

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
