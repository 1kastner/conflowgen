import os
import tempfile
import unittest
from contextlib import contextmanager

from conflowgen.cli.spreadsheet import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
    create_input_spreadsheet,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.distribution_seeders.container_dwell_time_distribution_seeder import (
    DEFAULT_CONTAINER_DWELL_TIME_DISTRIBUTIONS,
)
from conflowgen.domain_models.distribution_seeders.container_length_distribution_seeder import (
    DEFAULT_CONTAINER_LENGTH_FREQUENCIES,
)
from conflowgen.domain_models.distribution_seeders.container_weight_distribution_seeder import (
    DEFAULT_CONTAINER_WEIGHT_DISTRIBUTION,
)
from conflowgen.domain_models.distribution_seeders.mode_of_transport_distribution_seeder import (
    DEFAULT_MODE_OF_TRANSPORT_DISTRIBUTION,
)
from conflowgen.domain_models.distribution_seeders.storage_requirement_distribution_seeder import (
    DEFAULT_STORAGE_REQUIREMENT_DISTRIBUTION,
)
from conflowgen.domain_models.distribution_seeders.truck_arrival_distribution_seeder import (
    DEFAULT_TRUCK_ARRIVAL_DISTRIBUTION_WITH_NO_ARRIVAL_MANAGEMENT,
)
from openpyxl import load_workbook


class TestCreateInputSpreadsheet(unittest.TestCase):
    @contextmanager
    def _temporary_workbook(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(
                temporary_directory, "input_distributions.xlsx"
            )
            workbook = None
            try:
                create_input_spreadsheet(spreadsheet_path, overwrite=False)
                workbook = load_workbook(spreadsheet_path, data_only=True)
                yield workbook
            finally:
                if workbook is not None:
                    workbook.close()
                if database_proxy.obj is not None:
                    database_proxy.obj.close()

    def _assert_sheet_matches(
        self, workbook, sheet_name, expected_rows, key_column_count
    ):
        sheet = workbook[sheet_name]
        column_count = len(expected_rows[0])
        actual_rows = [
            row
            for row in sheet.iter_rows(
                min_row=4,
                min_col=2,
                max_col=column_count + 1,
                values_only=True,
            )
            if any(value is not None for value in row)
        ]
        actual = {
            tuple(row[:key_column_count]): tuple(row[key_column_count:])
            for row in actual_rows
        }
        expected = {
            tuple(row[:key_column_count]): tuple(row[key_column_count:])
            for row in expected_rows
        }

        self.assertEqual(len(actual_rows), len(expected_rows))
        self.assertEqual(actual.keys(), expected.keys())
        for key, expected_values in expected.items():
            for actual_value, expected_value in zip(actual[key], expected_values):
                if isinstance(expected_value, (int, float)):
                    if not isinstance(actual_value, (int, float)):
                        self.fail(
                            f"Expected a numeric value for {key}, got {actual_value!r}"
                        )
                    self.assertAlmostEqual(actual_value, expected_value, delta=0.001)
                else:
                    self.assertEqual(actual_value, expected_value)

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
            self.assertFalse(properties_sheet["C4"].protection.locked)

            distribution_sheet = workbook[CONTAINER_LENGTH_DISTRIBUTION_SHEET]
            self.assertTrue(distribution_sheet["B3"].protection.locked)
            self.assertFalse(distribution_sheet["B4"].protection.locked)
            self.assertFalse(distribution_sheet["C4"].protection.locked)
            self.assertTrue(distribution_sheet["A4"].protection.locked)
            self.assertTrue(distribution_sheet["B1"].protection.locked)
            self.assertFalse(
                distribution_sheet.column_dimensions["B"].protection.locked
            )
            self.assertTrue(
                distribution_sheet.column_dimensions["D"].protection.locked
            )

            scheduled_vehicles_sheet = workbook["Scheduled Vehicles"]
            self.assertFalse(scheduled_vehicles_sheet["B4"].protection.locked)
            self.assertFalse(scheduled_vehicles_sheet["J4"].protection.locked)
            self.assertTrue(scheduled_vehicles_sheet["K4"].protection.locked)
            self.assertFalse(
                scheduled_vehicles_sheet.column_dimensions["B"].protection.locked
            )

    def test_container_length_sheet_contains_default_values(self):
        expected_rows = [
            (str(container_length), fraction)
            for container_length, fraction in DEFAULT_CONTAINER_LENGTH_FREQUENCIES.items()
        ]
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                CONTAINER_LENGTH_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=1,
            )

    def test_container_weight_sheet_contains_default_values(self):
        expected_rows = []
        for container_length, distribution in (
            DEFAULT_CONTAINER_WEIGHT_DISTRIBUTION.items()
        ):
            total = sum(distribution.values())
            if total:
                normalized_distribution = {
                    weight_category: fraction / total
                    for weight_category, fraction in distribution.items()
                }
            else:
                normalized_distribution = {
                    weight_category: 1 / len(distribution)
                    for weight_category in distribution
                }
            expected_rows.extend(
                (str(container_length), weight_category, fraction)
                for weight_category, fraction in normalized_distribution.items()
            )
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=2,
            )

    def test_storage_requirement_sheet_contains_default_values(self):
        expected_rows = [
            (str(container_length), str(requirement), fraction)
            for container_length, requirements in (
                DEFAULT_STORAGE_REQUIREMENT_DISTRIBUTION.items()
            )
            for requirement, fraction in requirements.items()
        ]
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=2,
            )

    def test_mode_of_transport_sheet_contains_default_values(self):
        expected_rows = []
        for delivered_by, distribution in DEFAULT_MODE_OF_TRANSPORT_DISTRIBUTION.items():
            total = sum(distribution.values())
            expected_rows.extend(
                (
                    str(delivered_by),
                    str(picked_up_by),
                    0 if fraction == 0 else fraction / total,
                )
                for picked_up_by, fraction in distribution.items()
            )
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=2,
            )

    def test_truck_arrival_sheet_contains_default_values(self):
        expected_rows = list(
            DEFAULT_TRUCK_ARRIVAL_DISTRIBUTION_WITH_NO_ARRIVAL_MANAGEMENT.items()
        )
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=1,
            )

    def test_dwell_time_sheet_contains_default_values(self):
        expected_rows = [
            (
                str(delivered_by),
                str(picked_up_by),
                str(requirement),
                distribution["distribution_name"],
                distribution["average_number_of_hours"],
                distribution.get("variance"),
                distribution["minimum_number_of_hours"],
                distribution["maximum_number_of_hours"],
            )
            for delivered_by, picked_up_distributions in (
                DEFAULT_CONTAINER_DWELL_TIME_DISTRIBUTIONS.items()
            )
            for picked_up_by, requirements in picked_up_distributions.items()
            for requirement, distribution in requirements.items()
        ]
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=3,
            )
