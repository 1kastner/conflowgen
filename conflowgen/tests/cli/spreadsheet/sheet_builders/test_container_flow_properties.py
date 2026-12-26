from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestContainerFlowProperties(SpreadsheetTestCase):
    def test_container_flow_generation_properties_have_explanations(self):
        expected_properties = {
            "name",
            "start_date",
            "end_date",
            "transportation_buffer",
            "ramp_up_period",
            "ramp_down_period",
            "conflowgen_version",
        }
        with self._temporary_workbook() as workbook:
            sheet = workbook["Container flow generation"]
            self.assertEqual(sheet["B3"].value, "Property")
            self.assertEqual(sheet["C3"].value, "Value")
            self.assertEqual(sheet["D3"].value, "Explanation")
            explanations = {}
            for row in range(4, 4 + len(expected_properties)):
                property_name = sheet.cell(row=row, column=2).value
                explanation = sheet.cell(row=row, column=4)
                explanations[property_name] = explanation.value
                self.assertIsInstance(explanation.value, str)
                self.assertGreater(len(explanation.value), 40)
                self.assertTrue(explanation.alignment.wrap_text)
                self.assertTrue(explanation.protection.locked)
                self.assertGreaterEqual(sheet.row_dimensions[row].height, 30)

            self.assertEqual(set(explanations), expected_properties)
            self.assertIn("20%", explanations["transportation_buffer"])
            self.assertIn("date", explanations["ramp_up_period"])
            self.assertIn("date", explanations["ramp_down_period"])
            self.assertEqual(sheet.column_dimensions["D"].width, 100)
