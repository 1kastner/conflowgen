import datetime
import unittest
from unittest import mock

import openpyxl
from conflowgen.cli.spreadsheet.constants import SCHEDULED_VEHICLES_SHEET
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport


class TestScheduledVehicleReader(unittest.TestCase):
    @staticmethod
    def _scheduled_vehicle_row(**overrides):
        row = {
            "vehicle_type": "feeder",
            "service_name": "Example feeder",
            "arrival_date": "2025-01-03",
            "arrival_time": "11:30",
            "capacity": 800,
            "inbound_volume": 200,
            "arrival_interval": 7,
            "destination": "DEBRV",
            "fraction": 1,
        }
        row.update(overrides)
        return tuple(row.values())

    @staticmethod
    def _create_workbook(*rows):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = SCHEDULED_VEHICLES_SHEET
        for row_number, row in enumerate(rows, start=5):
            for column_index, value in enumerate(row, start=2):
                sheet.cell(row=row_number, column=column_index, value=value)
        return workbook

    def _assert_rejected(self, rows, error_type, message):
        workbook = self._create_workbook(*rows)
        try:
            with self.assertRaisesRegex(error_type, message):
                add_scheduled_vehicles(workbook)
        finally:
            workbook.close()

    def test_missing_scheduled_vehicles_sheet_is_skipped(self):
        workbook = openpyxl.Workbook()
        try:
            add_scheduled_vehicles(workbook)
        finally:
            workbook.close()

    def test_valid_rows_are_parsed_and_forwarded_as_one_service(self):
        workbook = self._create_workbook(
            self._scheduled_vehicle_row(
                capacity="800.0",
                inbound_volume="200",
                arrival_interval="7",
                fraction=0.6,
            ),
            self._scheduled_vehicle_row(
                capacity="800",
                inbound_volume="200.0",
                arrival_interval=7,
                destination="CNSHG",
                fraction=0.4,
            ),
        )
        try:
            with mock.patch(
                "conflowgen.cli.spreadsheet.scheduled_vehicle_reader.PortCallManager"
            ) as port_call_manager_class:
                add_scheduled_vehicles(workbook)
        finally:
            workbook.close()

        port_call_manager_class.return_value.add_service_that_calls_terminal.assert_called_once_with(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Example feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 3),
            vehicle_arrives_at_time=datetime.time(11, 30),
            average_vehicle_capacity=800,
            average_inbound_container_volume=200,
            next_destinations=[("DEBRV", 0.6), ("CNSHG", 0.4)],
            vehicle_arrives_every_k_days=7,
        )

    def test_rejects_destination_fraction_out_of_range(self):
        self._assert_rejected(
            [self._scheduled_vehicle_row(fraction=1.1)],
            ValueError,
            "Invalid destination fraction",
        )

    def test_rejects_duplicate_destination_for_service(self):
        service_row = self._scheduled_vehicle_row(fraction=0.5)
        self._assert_rejected(
            [service_row, service_row], ValueError, "Duplicate destination"
        )

    def test_rejects_destination_fractions_that_do_not_sum_to_one(self):
        self._assert_rejected(
            [
                self._scheduled_vehicle_row(fraction=0.4),
                self._scheduled_vehicle_row(
                    destination="CNSHG", fraction=0.4
                ),
            ],
            ValueError,
            "must sum to 1",
        )

    def test_rejects_boolean_capacity(self):
        self._assert_rejected(
            [self._scheduled_vehicle_row(capacity=True)],
            TypeError,
            "Invalid capacity",
        )
