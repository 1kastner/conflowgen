from __future__ import annotations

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
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule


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
    """Create an Excel workbook containing ConFlowGen input templates."""
    print(f"Create XLSX file at {file_path}")
    if os.path.isfile(file_path):
        if not overwrite:
            print(f"The file {file_path} already exists!")
            return
        print(f"The file {file_path} will be overwritten")

    workbook = openpyxl.Workbook()
    metadata_sheet = _create_sheet(workbook, "ConFlowGen metadata", 0)
    metadata_sheet["B4"] = "Version"
    metadata_sheet["C4"] = metadata.__version__
    metadata_sheet["B5"] = "Description"
    metadata_sheet["C5"] = metadata.__description__

    DatabaseChooser(DatabaseChooser.DatabaseType.SQLITE).create_new_sqlite_database(":memory:")
    _add_example_vehicles()

    container_flow_generation_sheet = _create_sheet(
        workbook, "Container flow generation"
    )
    container_flow_generation_properties = (
        ContainerFlowGenerationManager().get_properties()
    )
    for row_index, (key, value) in enumerate(
        container_flow_generation_properties.items(),
        start=DEFAULT_ROW_OFFSET_OF_TABLE,
    ):
        container_flow_generation_sheet[f"B{row_index}"] = key
        container_flow_generation_sheet[f"C{row_index}"] = value

    length_distribution_sheet = _create_sheet(
        workbook, CONTAINER_LENGTH_DISTRIBUTION_SHEET
    )
    container_length_distribution = (
        ContainerLengthDistributionManager().get_container_length_distribution()
    )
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
    weight_distribution = (
        ContainerWeightDistributionManager().get_container_weight_distribution()
    )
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
            [
                (destination.destination_name, destination.fraction)
                for destination in destinations
            ]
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

    del workbook["Sheet"]
    for sheet in workbook:
        for column in "ABCDEFGHIJ":
            sheet.column_dimensions[column].width = 20

    workbook.active = metadata_sheet
    workbook.save(file_path)
