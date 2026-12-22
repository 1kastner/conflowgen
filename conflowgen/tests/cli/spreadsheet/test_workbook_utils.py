import unittest

import openpyxl
from conflowgen.cli.spreadsheet.workbook_utils import (
    create_sheet,
    read_table_rows,
    write_table,
)


class TestWorkbookUtils(unittest.TestCase):
    def test_create_sheet_sets_title_format_and_merge(self):
        workbook = openpyxl.Workbook()
        try:
            sheet = create_sheet(
                workbook,
                "Input distribution",
                last_column="D",
            )

            self.assertEqual(sheet["B2"].value, "Input distribution")
            self.assertTrue(sheet["B2"].font.bold)
            self.assertEqual(sheet["B2"].alignment.horizontal, "center")
            self.assertIn("B2:D2", {str(merged) for merged in sheet.merged_cells.ranges})
        finally:
            workbook.close()

    def test_write_and_read_table_rows(self):
        workbook = openpyxl.Workbook()
        try:
            sheet = workbook.active
            write_table(sheet, ["Name", "Fraction"], [("feeder", 0.75), ("", None)])

            self.assertEqual((sheet["B3"].value, sheet["C3"].value), ("Name", "Fraction"))
            self.assertEqual(
                list(read_table_rows(sheet, 2)),
                [("feeder", 0.75), ("", None)],
            )

            sheet["B5"] = None
            sheet["C5"] = None
            self.assertEqual(list(read_table_rows(sheet, 2)), [("feeder", 0.75)])
        finally:
            workbook.close()
