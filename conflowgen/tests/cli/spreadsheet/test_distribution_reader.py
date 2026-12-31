import unittest
from unittest import mock

import openpyxl
from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.distribution_reader import read_distributions


class TestDistributionReader(unittest.TestCase):
    def test_missing_distribution_worksheets_are_skipped(self):
        workbook = openpyxl.Workbook()
        try:
            read_distributions(workbook)
        finally:
            workbook.close()

    def test_each_distribution_is_parsed_and_set(self):
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        distribution_rows = {
            CONTAINER_LENGTH_DISTRIBUTION_SHEET: [("20", 0.75)],
            CONTAINER_WEIGHT_DISTRIBUTION_SHEET: [("20", "heavy", 1.0)],
            EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET: [("20", 2)],
            STORAGE_REQUIREMENT_DISTRIBUTION_SHEET: [("20", "dry", 1.0)],
            MODE_OF_TRANSPORT_DISTRIBUTION_SHEET: [("truck", "feeder", 1.0)],
            TRUCK_ARRIVAL_DISTRIBUTION_SHEET: [(1, 0.5)],
            CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET: [
                ("truck", "feeder", "dry", "Uniform", 12, None, 1, 24)
            ],
        }
        for sheet_name, rows in distribution_rows.items():
            sheet = workbook.create_sheet(sheet_name)
            for row_index, row in enumerate(rows, start=5):
                for column_index, value in enumerate(row, start=2):
                    sheet.cell(row=row_index, column=column_index, value=value)

        manager_names = (
            "ContainerLengthDistributionManager",
            "ContainerWeightDistributionManager",
            "StorageRequirementDistributionManager",
            "ModeOfTransportDistributionManager",
            "TruckArrivalDistributionManager",
            "ContainerDwellTimeDistributionManager",
        )
        with mock.patch.multiple(
            "conflowgen.cli.spreadsheet.distribution_reader",
            **{name: mock.DEFAULT for name in manager_names},
        ) as managers:
            try:
                read_distributions(workbook)
            finally:
                workbook.close()

        expected_calls = {
            "ContainerLengthDistributionManager": (
                "set_container_length_distribution",
                {"20": 0.75},
            ),
            "ContainerWeightDistributionManager": (
                "set_container_weight_distribution",
                {"20": {"heavy": 1.0}},
            ),
            "StorageRequirementDistributionManager": (
                "set_storage_requirement_distribution",
                {"20": {"dry": 1.0}},
            ),
            "ModeOfTransportDistributionManager": (
                "set_mode_of_transport_distribution",
                {"truck": {"feeder": 1.0}},
            ),
            "TruckArrivalDistributionManager": (
                "set_truck_arrival_distribution",
                {1: 0.5},
            ),
            "ContainerDwellTimeDistributionManager": (
                "set_container_dwell_time_distribution",
                {
                    "truck": {
                        "feeder": {
                            "dry": {
                                "distribution_name": "Uniform",
                                "average_number_of_hours": 12,
                                "variance": None,
                                "minimum_number_of_hours": 1,
                                "maximum_number_of_hours": 24,
                            }
                        }
                    }
                },
            ),
        }
        managers["ContainerWeightDistributionManager"].return_value.set_empty_container_weight_distribution.assert_called_once_with(
            {"20": 2}
        )
        for manager_name, (method_name, expected) in expected_calls.items():
            with self.subTest(manager=manager_name):
                getattr(managers[manager_name].return_value, method_name).assert_called_once_with(
                    expected
                )
