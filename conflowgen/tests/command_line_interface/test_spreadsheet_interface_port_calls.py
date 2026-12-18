import datetime
import os
import tempfile
import unittest
from unittest import mock

from conflowgen.command_line_interface.spreadsheet_interface import (
    SCHEDULED_VEHICLES_SHEET,
    create_container_flow,
    create_input_spreadsheet,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from openpyxl import load_workbook


class TestSpreadsheetInterfacePortCalls(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.spreadsheet_path = os.path.join(
            self.temporary_directory.name, "input_distributions.xlsx"
        )
        create_input_spreadsheet(self.spreadsheet_path, overwrite=False)
        database_proxy.obj.close()

    def tearDown(self):
        if database_proxy.obj is not None:
            database_proxy.obj.close()
        self.temporary_directory.cleanup()

    def test_spreadsheet_contains_five_example_services(self):
        workbook = load_workbook(self.spreadsheet_path, data_only=True)
        rows = [
            row
            for row in workbook[SCHEDULED_VEHICLES_SHEET].iter_rows(
                min_row=4, min_col=2, max_col=10, values_only=True
            )
            if any(value is not None for value in row)
        ]
        workbook.close()

        self.assertEqual(len(rows), 5)
        self.assertEqual(
            {str(row[1]) for row in rows},
            {
                "Example deep-sea service",
                "Example feeder service",
                "Example barge service",
                "Example train service 1",
                "Example train service 2",
            },
        )

    def test_scheduled_vehicles_are_added_through_port_call_manager(self):
        workbook = load_workbook(self.spreadsheet_path)
        sheet = workbook[SCHEDULED_VEHICLES_SHEET]
        sheet.append(
            [
                None,
                ModeOfTransport.feeder.value,
                "LX050",
                datetime.date(2025, 1, 3),
                datetime.time(11, 30),
                800,
                200,
                7,
                "DEBRV",
                0.6,
            ]
        )
        sheet.append(
            [
                None,
                ModeOfTransport.feeder.value,
                "LX050",
                datetime.date(2025, 1, 3),
                datetime.time(11, 30),
                800,
                200,
                7,
                "RULED",
                0.4,
            ]
        )
        sheet.append(
            [
                None,
                ModeOfTransport.train.value,
                "JR03A",
                datetime.date(2025, 1, 4),
                datetime.time(17),
                90,
                75,
                -1,
                None,
                None,
            ]
        )
        workbook.save(self.spreadsheet_path)
        workbook.close()

        with mock.patch(
            "conflowgen.command_line_interface.spreadsheet_interface."
            "ContainerFlowGenerationManager.generate"
        ), mock.patch(
            "conflowgen.command_line_interface.spreadsheet_interface."
            "ExportContainerFlowManager.export"
        ):
            create_container_flow(self.spreadsheet_path, overwrite=False)

        self.assertEqual(Schedule.select().count(), 7)

        feeder = Schedule.get(
            (Schedule.service_name == "LX050")
            & (Schedule.vehicle_type == ModeOfTransport.feeder)
        )
        self.assertEqual(feeder.vehicle_arrives_at, datetime.date(2025, 1, 3))
        self.assertEqual(feeder.vehicle_arrives_at_time, datetime.time(11, 30))
        self.assertEqual(feeder.average_vehicle_capacity, 800)
        self.assertEqual(feeder.average_inbound_container_volume, 200)
        self.assertEqual(feeder.vehicle_arrives_every_k_days, 7)
        feeder_destinations = list(
            Destination.select()
            .where(Destination.belongs_to_schedule == feeder)
            .order_by(Destination.sequence_id)
        )
        self.assertEqual(
            [
                (destination.destination_name, destination.fraction)
                for destination in feeder_destinations
            ],
            [("DEBRV", 0.6), ("RULED", 0.4)],
        )

        train = Schedule.get(
            (Schedule.service_name == "JR03A")
            & (Schedule.vehicle_type == ModeOfTransport.train)
        )
        self.assertEqual(train.vehicle_arrives_every_k_days, -1)
        self.assertEqual(
            Destination.select()
            .where(Destination.belongs_to_schedule == train)
            .count(),
            0,
        )
