from unittest.mock import patch

import openpyxl
from conflowgen import metadata
from conflowgen.cli.spreadsheet.sheet_builders.metadata import (
    SPREADSHEET_TEMPLATE_VERSION,
    create_metadata_sheet,
)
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
            self.assertEqual(sheet["B9"].value, "Template format version")
            self.assertEqual(sheet["C9"].value, SPREADSHEET_TEMPLATE_VERSION)
            self.assertTrue(sheet["C4"].protection.locked)

    @patch(
        "conflowgen.cli.spreadsheet.sheet_builders.metadata.subprocess.run"
    )
    def test_metadata_contains_latest_commit_information(self, run):
        run.return_value.stdout = (
            "0123456789abcdef0123456789abcdef01234567"
            "\x1f2026-12-28T01:27:04+01:00"
            "\x1fAdd previews and analyses to excel interface"
        )
        workbook = openpyxl.Workbook()
        sheet = create_metadata_sheet(workbook)

        self.assertEqual(sheet["B6"].value, "Latest commit")
        self.assertEqual(sheet["C6"].value, "0123456789ab")
        self.assertEqual(sheet["B7"].value, "Commit date")
        self.assertEqual(sheet["C7"].value, "2026-12-28T01:27:04+01:00")
        self.assertEqual(sheet["B8"].value, "Commit subject")
        self.assertEqual(
            sheet["C8"].value, "Add previews and analyses to excel interface"
        )

    @patch(
        "conflowgen.cli.spreadsheet.sheet_builders.metadata.subprocess.run",
        side_effect=FileNotFoundError,
    )
    def test_metadata_marks_commit_information_unavailable_without_git(
        self, _run
    ):
        workbook = openpyxl.Workbook()
        sheet = create_metadata_sheet(workbook)

        self.assertEqual(sheet["C6"].value, "Unavailable")
        self.assertEqual(sheet["C7"].value, "Unavailable")
        self.assertEqual(sheet["C8"].value, "Unavailable")
