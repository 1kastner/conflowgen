import unittest

import openpyxl
from conflowgen.cli.spreadsheet.constants import SCHEDULED_VEHICLES_SHEET
from conflowgen.cli.spreadsheet.scheduled_vehicle_reader import (
    add_scheduled_vehicles,
)


class TestScheduledVehicleReader(unittest.TestCase):
    def test_missing_scheduled_vehicles_sheet_is_skipped(self):
        workbook = openpyxl.Workbook()
        try:
            add_scheduled_vehicles(workbook)
        finally:
            workbook.close()

    def test_rejects_destination_fraction_out_of_range(self):
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        sheet.title = SCHEDULED_VEHICLES_SHEET
        row = (
            "feeder",
            "Example feeder",
            "2025-01-03",
            "11:30",
            800,
            200,
            7,
            "DEBRV",
            1.1,
        )
        for column_index, value in enumerate(row, start=2):
            sheet.cell(row=4, column=column_index, value=value)
        try:
            with self.assertRaisesRegex(ValueError, "Invalid destination fraction"):
                add_scheduled_vehicles(workbook)
        finally:
            workbook.close()
