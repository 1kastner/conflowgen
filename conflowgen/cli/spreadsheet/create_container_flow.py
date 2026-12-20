from __future__ import annotations

import datetime
import math
import os
import typing

import openpyxl
import openpyxl.workbook
import openpyxl.worksheet.worksheet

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
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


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
                f"Invalid vehicle type in row {row_number}: "
                f"{raw_vehicle_type!r} in table {SCHEDULED_VEHICLES_SHEET}"
            ) from error
        if vehicle_type not in ModeOfTransport.get_scheduled_vehicles():
            raise ValueError(
                f"Vehicle type {vehicle_type} in row {row_number} cannot be added "
                "through PortCallManager"
            )

        if not isinstance(service_name, str) or not service_name.strip():
            raise ValueError(
                f"Missing or invalid service name in row {row_number}: "
                f"{service_name!r} in table {SCHEDULED_VEHICLES_SHEET}"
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
                f"({vehicle_type}) at row {row_number} in table "
                f"{SCHEDULED_VEHICLES_SHEET}"
            )

        if destination_name is None and raw_destination_fraction is None:
            if service["destinations"] or service["has_empty_destination_row"]:
                raise ValueError(
                    f"Invalid empty destination entry for '{service_name}' "
                    f"({vehicle_type}) in row {row_number} in table "
                    f"{SCHEDULED_VEHICLES_SHEET}"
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
                f"Missing or invalid destination and fraction in row {row_number} "
                f"in table {SCHEDULED_VEHICLES_SHEET}"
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
        if any(name == destination_name for name, _ in service["destinations"]):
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
        print(
            f"Add a {vehicle_type} service called '{service_name}' first arriving "
            f"on {arrival_date} (then calling again every {arrival_interval} days) "
            f"with a TEU capacity of {capacity} and an inbound container volume "
            f"of {inbound_volume}."
        )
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


def create_container_flow(file_path: str, overwrite: bool) -> None:
    """Read an input workbook and generate container flow data."""
    print(f"Read XLSX file at {file_path} to create container flows")

    if not os.path.isfile(file_path):
        print(f"The file {file_path} does not exists!")
        return

    workbook = openpyxl.load_workbook(file_path)
    file_path_without_ending = ".".join(file_path.split(".")[:-1])
    path_to_sqlite_file = os.path.join(
        os.path.dirname(file_path),
        file_path_without_ending + ".sqlite",
    )
    if os.path.isfile(path_to_sqlite_file):
        if not overwrite:
            print(f"The file {path_to_sqlite_file} already exists!")
            return
        print(f"The file {path_to_sqlite_file} will be overwritten")

    DatabaseChooser().create_new_sqlite_database(
        path_to_sqlite_file,
        overwrite=overwrite,
    )
    print(f"Create container flow database: {path_to_sqlite_file}")

    container_flow_generation_manager = ContainerFlowGenerationManager()
    container_flow_generation_sheet = workbook["Container flow generation"]
    container_flow_generation_properties = {}
    for row_index in range(
        DEFAULT_ROW_OFFSET_OF_TABLE,
        container_flow_generation_sheet.max_row + 1,
    ):
        key = container_flow_generation_sheet[f"B{row_index}"].value
        value = container_flow_generation_sheet[f"C{row_index}"].value
        if key == "conflowgen_version":
            continue
        container_flow_generation_properties[key] = value
    print(
        "Parsed container flow generation properties: "
        f"{container_flow_generation_properties}"
    )
    if not container_flow_generation_properties["end_date"]:
        container_flow_generation_properties["end_date"] = datetime.datetime.now()
    if not container_flow_generation_properties["start_date"]:
        container_flow_generation_properties["start_date"] = (
            container_flow_generation_properties["end_date"]
            - datetime.timedelta(days=21)
        )
    print(
        f"Updated container flow generation properties: "
        f"{container_flow_generation_properties} (start and end date must be set)"
    )
    container_flow_generation_manager.set_properties(
        **container_flow_generation_properties
    )
    print(
        "Set container flow generation properties: "
        f"{container_flow_generation_manager.get_properties()}"
    )

    length_distribution_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
    container_length_distribution = dict(_read_table_rows(length_distribution_sheet, 2))
    print(f"Parsed container length distribution: {container_length_distribution}")
    container_length_distribution_manager = ContainerLengthDistributionManager()
    container_length_distribution_manager.set_container_length_distribution(
        container_length_distribution
    )
    print(
        "Set container length distribution: "
        f"{container_length_distribution_manager.get_container_length_distribution()}"
    )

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
            "Parsed storage requirement distribution: "
            f"{storage_requirement_distribution}"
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
            "Parsed mode of transport distribution: "
            f"{mode_of_transport_distribution}"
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
