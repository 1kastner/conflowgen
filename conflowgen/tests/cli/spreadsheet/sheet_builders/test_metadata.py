from conflowgen import metadata
from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestMetadata(SpreadsheetTestCase):
    def test_metadata_is_last_and_contains_package_metadata(self):
        with self._temporary_workbook() as workbook:
            self.assertEqual(workbook.sheetnames[-1], "ConFlowGen metadata")
            sheet = workbook["ConFlowGen metadata"]
            self.assertEqual(sheet["B4"].value, "Version")
            self.assertEqual(sheet["C4"].value, metadata.__version__)
            self.assertEqual(sheet["B5"].value, "Description")
            self.assertEqual(sheet["C5"].value, metadata.__description__)
            self.assertTrue(sheet["C4"].protection.locked)
