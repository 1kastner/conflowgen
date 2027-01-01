from __future__ import annotations

import datetime

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.storage_requirement_distribution_repository import (
    StorageRequirementDistributionRepository,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule


def get_truck_export_estimates(
    start_date: datetime.date,
    end_date: datetime.date,
    mode_of_transport_distribution: dict[ModeOfTransport, dict[ModeOfTransport, float]] | None = None,
) -> dict[ModeOfTransport, tuple[float, float, float]]:
    """Estimate export TEU, scheduled capacity, and dwell hours by pickup mode."""
    modes = ModeOfTransport.get_scheduled_vehicles()
    inbound_teu = dict.fromkeys(modes, 0.0)
    scheduled_capacity = dict.fromkeys(modes, 0.0)
    for schedule in Schedule.select():
        if schedule.vehicle_type not in scheduled_capacity:
            continue
        arrival_time = schedule.vehicle_arrives_at_time
        assert arrival_time is not None, f"Scheduled arrival time is missing for {schedule.service_name}."
        arrivals = create_arrivals_within_time_range(
            start_date, schedule.vehicle_arrives_at, end_date,
            schedule.vehicle_arrives_every_k_days, arrival_time,
        )
        inbound_teu[schedule.vehicle_type] += len(arrivals) * schedule.average_inbound_container_volume
        scheduled_capacity[schedule.vehicle_type] += len(arrivals) * schedule.average_vehicle_capacity

    distribution = mode_of_transport_distribution
    if distribution is None:
        distribution = ModeOfTransportDistributionRepository.get_distribution()
    truck_teu = sum(inbound_teu[mode] * distribution[mode][ModeOfTransport.truck] for mode in modes)
    eligible = [
        mode for mode in modes
        if scheduled_capacity[mode] > 0 and distribution[ModeOfTransport.truck][mode] > 0
    ]
    total_weight = sum(distribution[ModeOfTransport.truck][mode] for mode in eligible)
    if not truck_teu or not total_weight:
        return {}

    lengths = ContainerLengthDistributionRepository.get_distribution()
    storage = StorageRequirementDistributionRepository.get_distribution()
    storage_fractions = {
        requirement: sum(
            lengths[length] * storage[length][requirement] for length in ContainerLength
        )
        for requirement in StorageRequirement
    }
    dwell_times = ContainerDwellTimeDistributionManager().get_container_dwell_time_distribution()[ModeOfTransport.truck]

    return {
        mode: (
            truck_teu * distribution[ModeOfTransport.truck][mode] / total_weight,
            scheduled_capacity[mode],
            max(sum(
                storage_fractions[requirement] * dwell_times[mode][requirement].average
                for requirement in StorageRequirement
            ), 0),
        )
        for mode in eligible
    }
