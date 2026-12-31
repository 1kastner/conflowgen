from __future__ import annotations

import openpyxl.workbook

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.api.container_length_distribution_manager import (
    ContainerLengthDistributionManager,
)
from conflowgen.api.container_weight_distribution_manager import (
    ContainerWeightDistributionManager,
)
from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
)
from conflowgen.api.storage_requirement_distribution_manager import (
    StorageRequirementDistributionManager,
)
from conflowgen.api.truck_arrival_distribution_manager import (
    TruckArrivalDistributionManager,
)
from conflowgen.cli.spreadsheet.constants import (
    CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET,
    CONTAINER_LENGTH_DISTRIBUTION_SHEET,
    CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
    MODE_OF_TRANSPORT_DISTRIBUTION_SHEET,
    STORAGE_REQUIREMENT_DISTRIBUTION_SHEET,
    TRUCK_ARRIVAL_DISTRIBUTION_SHEET,
)
from conflowgen.cli.spreadsheet.workbook_utils import read_table_rows


def read_container_length_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    length_distribution_sheet = workbook[sheet_name]
    container_length_distribution = dict(read_table_rows(length_distribution_sheet, 2))
    print(f"Parsed container length distribution: {container_length_distribution}")
    container_length_distribution_manager = ContainerLengthDistributionManager()
    container_length_distribution_manager.set_container_length_distribution(
        container_length_distribution
    )
    print(
        "Set container length distribution: "
        f"{container_length_distribution_manager.get_container_length_distribution()}"
    )


def read_container_weight_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    weight_distribution_sheet = workbook[sheet_name]
    container_weight_distribution = {}
    for container_length, weight_category, proportion in read_table_rows(
        weight_distribution_sheet, 3
    ):
        container_weight_distribution.setdefault(container_length, {})[
            weight_category
        ] = proportion
    print(f"Parsed container weight distribution: {container_weight_distribution}")
    container_weight_distribution_manager = ContainerWeightDistributionManager()
    container_weight_distribution_manager.set_container_weight_distribution(
        container_weight_distribution
    )


def read_empty_container_weight_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    empty_container_weight_sheet = workbook[sheet_name]
    empty_container_weight_distribution = dict(
        read_table_rows(empty_container_weight_sheet, 2)
    )
    print(
        "Parsed empty container weight distribution: "
        f"{empty_container_weight_distribution}"
    )
    container_weight_distribution_manager = ContainerWeightDistributionManager()
    container_weight_distribution_manager.set_empty_container_weight_distribution(
        empty_container_weight_distribution
    )


def read_storage_requirement_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    storage_requirement_sheet = workbook[sheet_name]
    storage_requirement_distribution = {}
    for container_length, storage_requirement, proportion in read_table_rows(
        storage_requirement_sheet, 3
    ):
        storage_requirement_distribution.setdefault(container_length, {})[
            storage_requirement
        ] = proportion
    print(
        "Parsed storage requirement distribution: "
        f"{storage_requirement_distribution}"
    )
    storage_requirement_distribution_manager = (
        StorageRequirementDistributionManager()
    )
    storage_requirement_distribution_manager.set_storage_requirement_distribution(
        storage_requirement_distribution
    )


def read_mode_of_transport_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    mode_of_transport_sheet = workbook[sheet_name]
    mode_of_transport_distribution = {}
    for delivered_by, picked_up_by, proportion in read_table_rows(
        mode_of_transport_sheet, 3
    ):
        mode_of_transport_distribution.setdefault(delivered_by, {})[
            picked_up_by
        ] = proportion
    print(
        "Parsed mode of transport distribution: "
        f"{mode_of_transport_distribution}"
    )
    mode_of_transport_distribution_manager = (
        ModeOfTransportDistributionManager()
    )
    mode_of_transport_distribution_manager.set_mode_of_transport_distribution(
        mode_of_transport_distribution
    )


def read_truck_arrival_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    truck_arrival_sheet = workbook[sheet_name]
    truck_arrival_distribution = dict(read_table_rows(truck_arrival_sheet, 2))
    print(f"Parsed truck arrival distribution: {truck_arrival_distribution}")
    truck_arrival_distribution_manager = TruckArrivalDistributionManager()
    truck_arrival_distribution_manager.set_truck_arrival_distribution(
        truck_arrival_distribution
    )


def read_container_dwell_time_distribution(
    workbook: openpyxl.workbook.Workbook,
    sheet_name: str,
) -> None:
    dwell_time_sheet = workbook[sheet_name]
    dwell_time_distribution = {}
    for (
        delivered_by,
        picked_up_by,
        storage_requirement,
        distribution_name,
        average,
        variance,
        minimum,
        maximum,
    ) in read_table_rows(dwell_time_sheet, 8):
        dwell_time_distribution.setdefault(delivered_by, {}).setdefault(
            picked_up_by, {}
        )[storage_requirement] = {
            "distribution_name": distribution_name,
            "average_number_of_hours": average,
            "variance": variance,
            "minimum_number_of_hours": minimum,
            "maximum_number_of_hours": maximum,
        }
    print(f"Parsed dwell time distribution: {dwell_time_distribution}")
    dwell_time_distribution_manager = ContainerDwellTimeDistributionManager()
    dwell_time_distribution_manager.set_container_dwell_time_distribution(
        dwell_time_distribution
    )


def read_distributions(workbook: openpyxl.workbook.Workbook) -> None:
    distribution_readers = (
        (CONTAINER_LENGTH_DISTRIBUTION_SHEET, read_container_length_distribution),
        (CONTAINER_WEIGHT_DISTRIBUTION_SHEET, read_container_weight_distribution),
        (
            EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET,
            read_empty_container_weight_distribution,
        ),
        (STORAGE_REQUIREMENT_DISTRIBUTION_SHEET, read_storage_requirement_distribution),
        (MODE_OF_TRANSPORT_DISTRIBUTION_SHEET, read_mode_of_transport_distribution),
        (TRUCK_ARRIVAL_DISTRIBUTION_SHEET, read_truck_arrival_distribution),
        (CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET, read_container_dwell_time_distribution),
    )
    for sheet_name, read_distribution in distribution_readers:
        if sheet_name in workbook.sheetnames:
            read_distribution(workbook, sheet_name)
