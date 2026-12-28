from __future__ import annotations

import datetime
import math
import typing

import openpyxl.workbook

from conflowgen.api.port_call_manager import PortCallManager
from conflowgen.cli.spreadsheet.constants import (
    DEFAULT_ROW_OFFSET_OF_TABLE,
    SCHEDULED_VEHICLES_SHEET,
)
from conflowgen.cli.spreadsheet.workbook_utils import read_table_rows
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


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


def add_scheduled_vehicles(workbook: openpyxl.workbook.Workbook) -> None:
    if SCHEDULED_VEHICLES_SHEET not in workbook.sheetnames:
        return

    vehicle_sheet = workbook[SCHEDULED_VEHICLES_SHEET]
    services: dict[
        tuple[ModeOfTransport, str],
        dict[str, typing.Any],
    ] = {}

    for row_number, row in enumerate(
        read_table_rows(vehicle_sheet, 9), start=DEFAULT_ROW_OFFSET_OF_TABLE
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
