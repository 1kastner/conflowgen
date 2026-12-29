import os
import tempfile
import unittest

from conflowgen.cli.spreadsheet import create_input_spreadsheet
from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations import (
    CHART_DATA_SHEET,
)
from conflowgen.cli.spreadsheet.sheet_builders.distribution_visualizations.common import (
    unique_column_values,
)
from conflowgen.domain_models.base_model import database_proxy
from openpyxl import load_workbook
from openpyxl.chart import BarChart, ScatterChart
from openpyxl.utils.cell import range_boundaries


class TestDistributionVisualizations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary_directory = tempfile.TemporaryDirectory()  # pylint: disable=consider-using-with
        spreadsheet_path = os.path.join(
            cls.temporary_directory.name, "input_distributions.xlsx"
        )
        create_input_spreadsheet(spreadsheet_path, overwrite=False)
        cls.workbook = load_workbook(spreadsheet_path, data_only=False)

    @classmethod
    def tearDownClass(cls):
        cls.workbook.close()
        if database_proxy.obj is not None:
            database_proxy.obj.close()
        cls.temporary_directory.cleanup()

    def test_every_distribution_sheet_has_visualization(self):
        expected_charts = {
            CONTAINER_LENGTH_DISTRIBUTION_SHEET: BarChart,
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET: BarChart,
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET: BarChart,
            TRUCK_ARRIVAL_DISTRIBUTION_SHEET: ScatterChart,
            CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET: ScatterChart,
        }
        for sheet_name, chart_type in expected_charts.items():
            with self.subTest(sheet=sheet_name):
                charts = self.workbook[sheet_name]._charts
                self.assertEqual(len(charts), 1)
                self.assertIsInstance(charts[0], chart_type)

        mode_sheet = self.workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
        conditional_ranges = [
            str(conditional_format.sqref)
            for conditional_format in mode_sheet.conditional_formatting
        ]
        self.assertIn("G4:K8", conditional_ranges)
        self.assertEqual(self.workbook[CHART_DATA_SHEET].sheet_state, "veryHidden")

    def test_charts_start_in_second_row_with_one_empty_column(self):
        expected_anchor_columns = {
            CONTAINER_LENGTH_DISTRIBUTION_SHEET: 5,
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET: 6,
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET: 6,
            TRUCK_ARRIVAL_DISTRIBUTION_SHEET: 5,
            CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET: 14,
        }
        for sheet_name, expected_column in expected_anchor_columns.items():
            with self.subTest(sheet=sheet_name):
                sheet = self.workbook[sheet_name]
                anchor = sheet._charts[0].anchor._from
                self.assertEqual(anchor.row, 1)
                self.assertEqual(anchor.col + 1, expected_column)
                empty_column = anchor.col
                self.assertIsNone(sheet.cell(row=2, column=empty_column).value)

    def test_probability_sum_checks_cover_unconditional_and_conditional_distributions(self):
        configurations = (
            (CONTAINER_LENGTH_DISTRIBUTION_SHEET, 6, None, "C"),
            (CONTAINER_WEIGHT_DISTRIBUTION_SHEET, 7, 2, "D"),
            (STORAGE_REQUIREMENT_DISTRIBUTION_SHEET, 7, 2, "D"),
            (MODE_OF_TRANSPORT_DISTRIBUTION_SHEET, 7, 2, "D"),
            (TRUCK_ARRIVAL_DISTRIBUTION_SHEET, 6, None, "C"),
        )
        for sheet_name, sum_column, group_column, fraction_column in configurations:
            with self.subTest(sheet=sheet_name):
                sheet = self.workbook[sheet_name]
                groups = (
                    [None]
                    if group_column is None
                    else unique_column_values(sheet, group_column)
                )
                for row, group in enumerate(groups, start=30):
                    expected_label = "All entries" if group is None else group
                    label_cell = sheet.cell(row=row, column=sum_column - 1)
                    sum_cell = sheet.cell(row=row, column=sum_column)
                    warning_cell = sheet.cell(row=row, column=sum_column + 1)
                    self.assertEqual(label_cell.value, expected_label)
                    if group_column is None:
                        expected_formula = f"=SUM(${fraction_column}:${fraction_column})"
                    else:
                        expected_formula = (
                            f"=SUMIF($B:$B,{label_cell.coordinate},"
                            f"${fraction_column}:${fraction_column})"
                        )
                    self.assertEqual(sum_cell.value, expected_formula)
                    self.assertEqual(sum_cell.number_format, "0.0%")
                    self.assertEqual(
                        warning_cell.value,
                        f'=IF({sum_cell.coordinate}<0.95,'
                        '"Please increase the percentages in the input area",'
                        f'IF({sum_cell.coordinate}>1.05,'
                        '"Please decrease the percentages in the input area",""))',
                    )
                    rules = [
                        rule
                        for conditional_format in sheet.conditional_formatting
                        if str(conditional_format.sqref) == sum_cell.coordinate
                        for rule in conditional_format.rules
                    ]
                    self.assertEqual(len(rules), 2)
                    self.assertEqual(
                        {rule.operator for rule in rules}, {"lessThan", "greaterThan"}
                    )
                    self.assertEqual(
                        {rule.formula[0] for rule in rules}, {"0.95", "1.05"}
                    )
                    for rule in rules:
                        self.assertEqual(rule.dxf.font.color.rgb, "FF9C0006")
                        self.assertTrue(rule.dxf.font.bold)

                if sheet_name != MODE_OF_TRANSPORT_DISTRIBUTION_SHEET:
                    chart_column = sheet._charts[0].anchor._from.col + 1
                    self.assertEqual(chart_column + 1, sum_column)
                self.assertEqual(
                    sheet.cell(row=29, column=sum_column).value, "Sum of percentages"
                )
                self.assertIsNone(sheet.cell(row=29, column=sum_column + 1).value)

    def test_check_colors_follow_group_inputs_and_leave_heatmap_intact(self):
        sheet = self.workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]

        def rules_for(cell_range):
            return next(
                item.rules for item in sheet.conditional_formatting
                if str(item.sqref) == cell_range
            )

        first_check = rules_for("F30:G30")[0]
        second_check = rules_for("F31:G31")[0]
        self.assertNotEqual(first_check.dxf.fill.fgColor.rgb, second_check.dxf.fill.fgColor.rgb)
        self.assertEqual(first_check.formula, ["_xlfn.ISFORMULA($G$30)"])
        for column in ("B", "C", "D"):
            input_rules = rules_for(f"{column}5:{column}1048576")
            for row, check in ((30, first_check), (31, second_check)):
                input_rule = input_rules[row - 30]
                self.assertEqual(input_rule.dxf.fill.fgColor.rgb, check.dxf.fill.fgColor.rgb)
                self.assertEqual(
                    input_rule.formula,
                    [f"AND(_xlfn.ISFORMULA($G${row}),NOT(ISBLANK({column}5)),$B5=$F${row})"],
                )

        warning = rules_for("H30")[0]
        self.assertEqual(warning.formula, ["_xlfn.ISFORMULA(H30)"])
        self.assertNotEqual(warning.dxf.fill.fgColor.rgb, first_check.dxf.fill.fgColor.rgb)
        gray = rules_for("A1:XFD1048576")[0]
        self.assertEqual(gray.formula, ['CELL("protect",A1)=1'])
        self.assertEqual(gray.dxf.fill.fgColor.rgb, "FFE7E6E6")
        self.assertLess(first_check.priority, gray.priority)
        self.assertLess(rules_for("G4:K8")[0].priority, gray.priority)
        self.assertEqual(rules_for("G4:K8")[0].type, "colorScale")

    def test_ungrouped_check_colors_all_populated_distribution_inputs(self):
        sheet = self.workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]
        rules = {
            str(item.sqref): item.rules
            for item in sheet.conditional_formatting
        }
        check = rules["E30:F30"][0]
        for column in ("B", "C"):
            inputs = rules[f"{column}5:{column}1048576"][0]
            self.assertEqual(
                inputs.formula,
                [f"AND(_xlfn.ISFORMULA($F$30),NOT(ISBLANK({column}5)))"],
            )
            self.assertEqual(inputs.dxf.fill.fgColor.rgb, check.dxf.fill.fgColor.rgb)
        self.assertNotIn("A1:XFD1048576", {
            str(item.sqref) for item in self.workbook[CHART_DATA_SHEET].conditional_formatting
        })

    def test_check_and_warning_colors_are_distinct_and_override_gray(self):
        first_check_colors = []
        for sheet in self.workbook.worksheets:
            if sheet.sheet_state != "visible":
                continue
            colors = set()
            first_color = None
            formats = list(sheet.conditional_formatting)
            gray = next(item.rules[0] for item in formats if str(item.sqref) == "A1:XFD1048576")
            for item in formats:
                for rule in item.rules:
                    if rule.type != "expression" or not rule.formula[0].startswith("_xlfn.ISFORMULA("):
                        continue
                    color = rule.dxf.fill.fgColor.rgb
                    if first_color is None:
                        first_color = color
                    self.assertNotIn(color, colors)
                    colors.add(color)
                    self.assertLess(rule.priority, gray.priority)
            if sheet.title in (
                MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
                TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
            ):
                first_check_colors.append(first_color)
            if colors:
                self.assertGreaterEqual(len(colors), 2)
        self.assertEqual(first_check_colors[0], first_check_colors[1])

    def test_conditional_chart_helper_ranges_do_not_overlap(self):
        weight_chart = self.workbook[CONTAINER_WEIGHT_DISTRIBUTION_SHEET]._charts[0]
        storage_chart = self.workbook[
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET
        ]._charts[0]
        weight_references = [series.val.numRef.f for series in weight_chart.series]
        storage_references = [series.val.numRef.f for series in storage_chart.series]

        def column_range(reference):
            cell_range = reference.split("!", maxsplit=1)[1].replace("$", "")
            minimum_column, _minimum_row, maximum_column, _maximum_row = (
                range_boundaries(cell_range)
            )
            return minimum_column, maximum_column

        self.assertLess(
            max(column_range(reference)[1] for reference in weight_references),
            min(column_range(reference)[0] for reference in storage_references),
        )
        for reference in weight_references + storage_references:
            cell_range = reference.split("!", maxsplit=1)[1].replace("$", "")
            first_cell = cell_range.split(":", maxsplit=1)[0]
            self.assertTrue(
                self.workbook[CHART_DATA_SHEET][first_cell].value.startswith(
                    "=SUMIFS("
                )
            )

    def test_mode_of_transport_heatmap_uses_live_formulas(self):
        sheet = self.workbook[MODE_OF_TRANSPORT_DISTRIBUTION_SHEET]
        self.assertEqual(sheet["F2"].value, "Mode of transport percentages")
        self.assertIsNone(sheet["E2"].value)
        self.assertTrue(sheet["G4"].value.startswith("=SUMIFS("))
        self.assertEqual(sheet["G4"].number_format, "0.0%")

    def test_truck_chart_uses_numeric_hour_axis(self):
        chart = self.workbook[TRUCK_ARRIVAL_DISTRIBUTION_SHEET]._charts[0]
        series = chart.series[0]
        self.assertIn("$B$4", series.xVal.numRef.f)
        self.assertIn("$C$4", series.yVal.numRef.f)
        self.assertEqual(chart.x_axis.majorUnit, 24)
        self.assertEqual(chart.scatterStyle, "line")

    def test_dwell_time_default_selection(self):
        sheet = self.workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
        self.assertEqual(len(sheet.data_validations.dataValidation), 3)
        self.assertEqual(sheet["L3"].value, "truck")
        self.assertEqual(sheet["L4"].value, "deep_sea_vessel")
        self.assertEqual(sheet["L5"].value, "standard")
        for cell_reference in ("L3", "L4", "L5"):
            self.assertFalse(sheet[cell_reference].protection.locked)

    def test_dwell_time_selectors_and_density_curve(self):
        sheet = self.workbook[CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET]
        helper = self.workbook[CHART_DATA_SHEET]
        self.assertEqual(len(sheet.data_validations.dataValidation), 3)
        for cell_reference in ("L3", "L4", "L5"):
            self.assertFalse(sheet[cell_reference].protection.locked)
        self.assertIsNone(sheet["L6"].value)
        self.assertTrue(helper["I11"].value.startswith("=INDEX("))
        self.assertEqual(helper["I16"].value, "=LN($I$13/($I$12-$I$14)^2+1)")
        self.assertEqual(helper["I17"].value, "=LN($I$12-$I$14)-$I$16/2")
        self.assertIn(
            "EXP(-((LN(H21-$I$14)-$I$17)^2)/(2*$I$16))",
            helper["I21"].value,
        )
        self.assertIn("SUM($I$21:$I$357)", helper["J21"].value)

        chart = sheet._charts[0]
        series = chart.series[0]
        self.assertIn("$K$21:$K$357", series.xVal.numRef.f)
        self.assertIn("$J$21:$J$357", series.yVal.numRef.f)
        self.assertEqual(helper["H21"].value, 0)
        self.assertEqual(helper["H22"].value, 1)
        self.assertEqual(helper["H357"].value, 336)
        self.assertEqual(helper["K21"].value, 0)
        self.assertAlmostEqual(helper["K22"].value, 1 / 24)
        self.assertEqual(helper["K357"].value, 14)
        self.assertEqual(chart.x_axis.scaling.min, 0)
        self.assertEqual(chart.x_axis.scaling.max, 14)
        self.assertEqual(chart.x_axis.majorUnit, 1)
        for row in range(21, 358):
            self.assertEqual(helper.cell(row=row, column=8).value, row - 21)
            self.assertAlmostEqual(helper.cell(row=row, column=11).value, (row - 21) / 24)
            self.assertTrue(helper.cell(row=row, column=9).value.startswith("=IF("))
            self.assertTrue(helper.cell(row=row, column=10).value.startswith("=IFERROR("))

    def test_excel_recalculates_formula_driven_visualizations(self):
        self.assertEqual(self.workbook.calculation.calcMode, "auto")
        self.assertTrue(self.workbook.calculation.fullCalcOnLoad)
        self.assertTrue(self.workbook.calculation.forceFullCalc)
