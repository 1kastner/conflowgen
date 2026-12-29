import unittest

from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.dwell_time import (
    DWELL_SAMPLE_COUNT,
    write_dwell_samples,
    write_dwell_selected_parameters,
)
from openpyxl import Workbook


class TestDwellTimeVisualization(unittest.TestCase):
    def setUp(self):
        self.workbook = Workbook()
        self.source_sheet = self.workbook.active
        self.source_sheet.title = "Dwell Time Distribution"
        self.helper_sheet = self.workbook.create_sheet("_chart_data")

    def tearDown(self):
        self.workbook.close()

    def test_write_dwell_samples_creates_hourly_points_for_fourteen_days(self):
        first_row, last_row = write_dwell_samples(self.helper_sheet)

        self.assertEqual(DWELL_SAMPLE_COUNT, 337)
        self.assertEqual((first_row, last_row), (21, 357))
        for row in range(first_row, last_row + 1):
            hour = row - first_row
            self.assertEqual(self.helper_sheet.cell(row=row, column=8).value, hour)
            self.assertAlmostEqual(
                self.helper_sheet.cell(row=row, column=11).value, hour / 24
            )
        self.assertIn(
            "EXP(-((LN(H21-$I$14)-$I$17)^2)/(2*$I$16))",
            self.helper_sheet["I21"].value,
        )
        self.assertIn("SUM($I$21:$I$357)", self.helper_sheet["J21"].value)

    def test_write_selected_parameters_uses_average_and_variance(self):
        write_dwell_selected_parameters(
            self.source_sheet,
            self.helper_sheet,
            first_lookup_row=11,
            last_lookup_row=13,
            selected_column_letter="L",
        )

        self.assertEqual(
            self.helper_sheet["I16"].value,
            "=LN($I$13/($I$12-$I$14)^2+1)",
        )
        self.assertEqual(
            self.helper_sheet["I17"].value,
            "=LN($I$12-$I$14)-$I$16/2",
        )
        self.assertIn("MATCH($I$10,$A$11:$A$13,0)", self.helper_sheet["I11"].value)
