from conflowgen.cli.spreadsheet import CONTAINER_LENGTH_DISTRIBUTION_SHEET
from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestCreateInputSpreadsheet(SpreadsheetTestCase):
    def test_workbook_protects_structure_and_locks_non_input_cells(self):
        with self._temporary_workbook() as workbook:
            self.assertTrue(workbook.security.lockStructure)
            for sheet in workbook.worksheets:
                self.assertTrue(sheet.protection.sheet)
                self.assertFalse(sheet.protection.selectLockedCells)
                self.assertFalse(sheet.protection.selectUnlockedCells)
                self.assertFalse(sheet.protection.insertRows)
                self.assertIsNone(sheet.protection.password)

            metadata_sheet = workbook["ConFlowGen metadata"]
            self.assertTrue(metadata_sheet["C4"].protection.locked)

            properties_sheet = workbook["Container flow generation"]
            self.assertTrue(properties_sheet["B4"].protection.locked)
            self.assertTrue(properties_sheet["C4"].protection.locked)
            self.assertFalse(properties_sheet["C5"].protection.locked)

            distribution_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
            self.assertTrue(distribution_sheet["B3"].protection.locked)
            self.assertTrue(distribution_sheet["B4"].protection.locked)
            self.assertTrue(distribution_sheet["C4"].protection.locked)
            self.assertFalse(distribution_sheet["B5"].protection.locked)
            self.assertFalse(distribution_sheet["C5"].protection.locked)
            self.assertTrue(distribution_sheet["A4"].protection.locked)
            self.assertTrue(distribution_sheet["B1"].protection.locked)
            self.assertFalse(
                distribution_sheet.column_dimensions["B"].protection.locked
            )
            self.assertTrue(
                distribution_sheet.column_dimensions["D"].protection.locked
            )

            scheduled_vehicles_sheet = workbook["Scheduled Vehicles"]
            self.assertTrue(scheduled_vehicles_sheet["B4"].protection.locked)
            self.assertTrue(scheduled_vehicles_sheet["J4"].protection.locked)
            self.assertFalse(scheduled_vehicles_sheet["B5"].protection.locked)
            self.assertFalse(scheduled_vehicles_sheet["J5"].protection.locked)
            self.assertTrue(scheduled_vehicles_sheet["K4"].protection.locked)
            self.assertFalse(
                scheduled_vehicles_sheet.column_dimensions["B"].protection.locked
            )
