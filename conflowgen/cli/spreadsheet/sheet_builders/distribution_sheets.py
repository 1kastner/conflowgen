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
from conflowgen.cli.spreadsheet.workbook_utils import create_sheet, write_table


def create_distribution_sheets(workbook: openpyxl.workbook.Workbook) -> None:
    length_distribution_sheet = create_sheet(
        workbook, CONTAINER_LENGTH_DISTRIBUTION_SHEET
    )
    container_length_distribution = (
        ContainerLengthDistributionManager().get_container_length_distribution()
    )
    write_table(
        length_distribution_sheet,
        ["Container length", "Percentage"],
        [
            (str(container_length), proportion)
            for container_length, proportion in container_length_distribution.items()
        ],
    )

    weight_distribution_sheet = create_sheet(
        workbook, CONTAINER_WEIGHT_DISTRIBUTION_SHEET, last_column="D"
    )
    weight_distribution = (
        ContainerWeightDistributionManager().get_container_weight_distribution()
    )
    write_table(
        weight_distribution_sheet,
        ["Container length", "Weight category", "Percentage"],
        [
            (str(container_length), weight_category, proportion)
            for container_length, weights in weight_distribution.items()
            for weight_category, proportion in weights.items()
        ],
    )

    empty_container_weight_sheet = create_sheet(
        workbook, EMPTY_CONTAINER_WEIGHT_DISTRIBUTION_SHEET
    )
    empty_container_weight_distribution = (
        ContainerWeightDistributionManager().get_empty_container_weight_distribution()
    )
    write_table(
        empty_container_weight_sheet,
        ["Container length", "Weight category"],
        [
            (str(container_length), weight_category)
            for container_length, weight_category
            in empty_container_weight_distribution.items()
        ],
    )

    storage_requirement_sheet = create_sheet(
        workbook, STORAGE_REQUIREMENT_DISTRIBUTION_SHEET, last_column="D"
    )
    storage_requirement_distribution = (
        StorageRequirementDistributionManager().get_storage_requirement_distribution()
    )
    write_table(
        storage_requirement_sheet,
        ["Container length", "Storage requirement", "Percentage"],
        [
            (str(container_length), str(storage_requirement), proportion)
            for container_length, requirements in storage_requirement_distribution.items()
            for storage_requirement, proportion in requirements.items()
        ],
    )

    mode_of_transport_sheet = create_sheet(
        workbook, MODE_OF_TRANSPORT_DISTRIBUTION_SHEET, last_column="D"
    )
    mode_of_transport_distribution = (
        ModeOfTransportDistributionManager().get_mode_of_transport_distribution()
    )
    write_table(
        mode_of_transport_sheet,
        ["Delivered by", "Picked up by", "Percentage"],
        [
            (str(delivered_by), str(picked_up_by), proportion)
            for delivered_by, destinations in mode_of_transport_distribution.items()
            for picked_up_by, proportion in destinations.items()
        ],
    )

    truck_arrival_sheet = create_sheet(workbook, TRUCK_ARRIVAL_DISTRIBUTION_SHEET)
    truck_arrival_distribution = (
        TruckArrivalDistributionManager().get_truck_arrival_distribution()
    )
    write_table(
        truck_arrival_sheet,
        ["Hour in week", "Percentage"],
        list(truck_arrival_distribution.items()),
    )

    dwell_time_sheet = create_sheet(
        workbook, CONTAINER_DWELL_TIME_DISTRIBUTION_SHEET, last_column="I"
    )
    dwell_time_distribution = (
        ContainerDwellTimeDistributionManager().get_container_dwell_time_distribution()
    )
    write_table(
        dwell_time_sheet,
        [
            "Delivered by",
            "Picked up by",
            "Storage requirement",
            "Distribution",
            "Average hours",
            "Variance",
            "Minimum hours",
            "Maximum hours",
        ],
        [
            (
                str(delivered_by),
                str(picked_up_by),
                str(storage_requirement),
                distribution.__class__.short_name,
                distribution.average,
                getattr(distribution, "variance", None),
                distribution.minimum,
                distribution.maximum,
            )
            for delivered_by, picked_up_distribution in dwell_time_distribution.items()
            for picked_up_by, requirements in picked_up_distribution.items()
            for storage_requirement, distribution in requirements.items()
        ],
    )
