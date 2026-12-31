from conflowgen.cli.spreadsheet import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.domain_models.distribution_seeders.container_dwell_time_distribution_seeder import (
    DEFAULT_CONTAINER_DWELL_TIME_DISTRIBUTIONS,
)
from conflowgen.domain_models.distribution_seeders.container_length_distribution_seeder import (
    DEFAULT_CONTAINER_LENGTH_FREQUENCIES,
)
from conflowgen.domain_models.distribution_seeders.container_weight_distribution_seeder import (
    DEFAULT_CONTAINER_WEIGHT_DISTRIBUTION,
)
from conflowgen.domain_models.distribution_seeders.empty_container_weight_seeder import (
    DEFAULT_EMPTY_CONTAINER_WEIGHT_DISTRIBUTION,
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
from conflowgen.tests.cli.spreadsheet.spreadsheet_test_case import SpreadsheetTestCase


class TestDistributionSheets(SpreadsheetTestCase):
    def test_percentage_columns_have_percentage_headers_and_formats(self):
        sheet_columns = {
            CONTAINER_LENGTH_DISTRIBUTION_SHEET: "C",
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET: "D",
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET: "D",
            MODE_OF_TRANSPORT_DISTRIBUTION_SHEET: "D",
            TRUCK_ARRIVAL_DISTRIBUTION_SHEET: "C",
        }
        with self._temporary_workbook() as workbook:
            for sheet_name, column in sheet_columns.items():
                with self.subTest(sheet=sheet_name):
                    sheet = workbook[sheet_name]
                    self.assertEqual(sheet[f"{column}4"].value, "Percentage")
                    self.assertEqual(sheet[f"{column}5"].number_format, "0.0%")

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

    def test_empty_container_weight_sheet_contains_default_values(self):
        expected_rows = [
            (str(container_length), weight_category)
            for container_length, weight_category
            in DEFAULT_EMPTY_CONTAINER_WEIGHT_DISTRIBUTION.items()
        ]
        with self._temporary_workbook() as workbook:
            self._assert_sheet_matches(
                workbook,
                EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
                expected_rows,
                key_column_count=1,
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
