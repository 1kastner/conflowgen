from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestInstructions(SpreadsheetTestCase):
    def test_instructions_sheet_is_first_and_explains_workflow(self):
        with self._temporary_workbook() as workbook:
            self.assertEqual(workbook.sheetnames[0], "How to use")
            self.assertEqual(workbook.active.title, "How to use")
            sheet = workbook["How to use"]
            instruction_text = "\n".join(
                str(sheet.cell(row=row, column=2).value or "")
                for row in range(4, sheet.max_row + 1)
            )
            for expected_text in (
                "Configure the container flow",
                "Review the input distributions",
                "Define scheduled vehicles",
                "conflowgen create_previews SpreadsheetInterface.xlsx",
                "This optional step prepares",
                "conflowgen create_container_flow SpreadsheetInterface.xlsx --analyses",
                "conflowgen create_analyses SpreadsheetInterface.sqlite",
                "Previews are optional",
                "Pandoc and Chrome/Chromium",
                "--overwrite",
                "examples/Spreadsheet_Interface/Readme.md",
            ):
                self.assertIn(expected_text, instruction_text)
            for obsolete_text in (
                "--reports",
                "conflowgen create_reports",
                "Current prepared previews are reused",
            ):
                self.assertNotIn(obsolete_text, instruction_text)
            self.assertFalse(sheet.sheet_view.showGridLines)
            self.assertTrue(sheet["B4"].font.bold)
            self.assertTrue(sheet["B4"].protection.locked)
            self.assertTrue(sheet["B5"].alignment.wrap_text)
