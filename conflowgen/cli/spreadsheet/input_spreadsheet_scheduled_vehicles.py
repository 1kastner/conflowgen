from __future__ import annotations

import datetime

import openpyxl.workbook

from conflowgen.api.port_call_manager import PortCallManager
from conflowgen.cli.spreadsheet.constants import SCHEDULED_VEHICLES_SHEET
from conflowgen.cli.spreadsheet.workbook_utils import create_sheet, write_table
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule


def add_example_vehicles() -> None:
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


def create_scheduled_vehicles_sheet(
    workbook: openpyxl.workbook.Workbook,
) -> None:
    vehicle_schedule_sheet = create_sheet(
        workbook, SCHEDULED_VEHICLES_SHEET, last_column="J"
    )
    vehicle_schedule_rows = []
    for schedule in Schedule.select().order_by(Schedule.id):  # pylint: disable=not-an-iterable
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
    write_table(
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
