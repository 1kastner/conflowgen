from __future__ import annotations

import datetime
import typing

from conflowgen.analyses.abstract_analysis import (
    get_hour_based_range,
    get_hour_based_time_window,
)
from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.application.services.inbound_and_outbound_vehicle_capacity_calculator_service import (
    InboundAndOutboundVehicleCapacityCalculatorService,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import UsedYardCapacityOverTime
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.storage_requirement_distribution_repository import (
    StorageRequirementDistributionRepository,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreview


class YardCapacityPreview(AbstractPreview):
    """
    Preview the yard capacity required by the scheduled container flow.

    The preview uses the expected container dwell time and scheduled vehicle arrivals,
    but does not create container instances. It is therefore suitable as a pre-generation
    estimate and can be compared with :class:`.YardCapacityAnalysis`.
    """

    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
    ):
        super().__init__(
            start_date=start_date,
            end_date=end_date,
            transportation_buffer=transportation_buffer,
        )

    def update(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
    ) -> None:
        super().update(
            start_date=start_date,
            end_date=end_date,
            transportation_buffer=transportation_buffer,
        )
        DataSummariesCache.reset_cache()

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: typing.Any,
    ) -> None:
        """
        This preview estimates occupancy from the stored dwell-time distribution.
        A custom mode-of-transport distribution is not required by the preview.
        """

    @DataSummariesCache.cache_result
    def get_average_used_yard_capacity(
        self,
        storage_requirement: str | typing.Collection | StorageRequirement = "all",
    ) -> float:
        """
        Estimate average yard occupancy in TEU without constructing an hourly time series.

        The estimate is scheduled inbound TEU multiplied by the weighted average dwell
        time in hours, divided by the scenario duration in hours (end date minus start
        date). Scheduled arrivals on both dates are included, consistent with other
        previews. Unscheduled truck deliveries are excluded from the scheduled volume;
        the dwell-time average uses the existing distribution-weighted calculation.
        This is an average estimate, not the peak capacity needed by the yard.

        Args:
            storage_requirement: ``"all"``, a collection of storage requirements,
                or one storage requirement. The scheduled TEU are scaled by the expected
                share of the selection; the dwell time is averaged over all requirements,
                consistent with :meth:`get_used_yard_capacity_over_time`.

        Returns:
            Expected average occupied yard capacity in TEU, or zero when no TEU are scheduled.
        """
        assert self.start_date is not None
        assert self.end_date is not None
        inbound = InboundAndOutboundVehicleCapacityCalculatorService.get_inbound_capacity_of_vehicles(
            self.start_date, self.end_date
        )
        scheduled_teu = sum(
            inbound.teu[vehicle_type]
            for vehicle_type in ModeOfTransport.get_scheduled_vehicles()
        )
        if scheduled_teu == 0:
            return 0.0
        dwell_hours = ContainerDwellTimeDistributionManager.get_average_container_dwell_time(
            self.start_date, self.end_date
        )
        duration_hours = (self.end_date - self.start_date).total_seconds() / 3600
        storage_fraction = self._get_storage_fraction(
            self._get_selected_storage_requirements(storage_requirement)
        )
        return scheduled_teu * storage_fraction * dwell_hours / duration_hours

    @DataSummariesCache.cache_result
    def get_used_yard_capacity_over_time(
        self,
        storage_requirement: str | typing.Collection | StorageRequirement = "all",
        smoothen_peaks: bool = True,
    ) -> UsedYardCapacityOverTime:
        """
        Estimate the yard occupancy in TEU and containers for each hour.

        Args:
            storage_requirement: ``"all"``, a collection of storage requirements,
                or one storage requirement. This argument is currently used to describe
                the requested result and is retained for comparison with the analysis API.
            smoothen_peaks: Whether to omit the final departure time window.
        """
        if not Schedule.select().exists():
            return UsedYardCapacityOverTime(teu={}, containers={})

        average_dwell_time = ContainerDwellTimeDistributionManager.get_average_container_dwell_time(
            self.start_date,
            self.end_date,
        )
        average_dwell_time = max(average_dwell_time, 0)

        container_stays: list[
            tuple[datetime.datetime, datetime.datetime, float]
        ] = []
        selected_storage_requirements = self._get_selected_storage_requirements(
            storage_requirement
        )
        storage_fraction = self._get_storage_fraction(selected_storage_requirements)
        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            for arrival in arrivals:
                departure = arrival + datetime.timedelta(
                    hours=float(average_dwell_time)
                )
                container_stays.append(
                    (
                        arrival,
                        departure,
                        float(schedule.average_inbound_container_volume)
                        * storage_fraction,
                    )
                )

        if not container_stays:
            return UsedYardCapacityOverTime(teu={}, containers={})

        first_arrival = min(stay[0] for stay in container_stays)
        last_departure = max(stay[1] for stay in container_stays)
        first_window = get_hour_based_time_window(first_arrival) - datetime.timedelta(
            hours=1
        )
        last_window = get_hour_based_time_window(last_departure) + datetime.timedelta(
            hours=1
        )
        time_windows = get_hour_based_range(
            first_window,
            last_window,
            include_end=not smoothen_peaks,
        )
        used_teu = {time_window: 0.0 for time_window in time_windows}
        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()
        for enters, leaves, teu in container_stays:
            enter_window = get_hour_based_time_window(enters)
            leave_window = get_hour_based_time_window(leaves)
            for time_window in get_hour_based_range(
                enter_window,
                leave_window,
                include_end=not smoothen_peaks,
            ):
                if time_window in used_teu:
                    used_teu[time_window] += teu

        used_containers = {
            time_window: round(teu / teu_factor)
            for time_window, teu in used_teu.items()
        }

        return UsedYardCapacityOverTime(
            teu=used_teu,
            containers=used_containers,
        )

    @staticmethod
    def _get_selected_storage_requirements(
        storage_requirement: str | typing.Collection | StorageRequirement,
    ) -> set[StorageRequirement]:
        if storage_requirement is None or storage_requirement == "all":
            return set(StorageRequirement)
        if isinstance(storage_requirement, StorageRequirement):
            return {storage_requirement}
        return set(storage_requirement)

    @staticmethod
    def _get_storage_fraction(
        selected_storage_requirements: set[StorageRequirement],
    ) -> float:
        if selected_storage_requirements == set(StorageRequirement):
            return 1.0
        container_length_distribution = (
            ContainerLengthDistributionRepository().get_distribution()
        )
        storage_requirement_distribution = (
            StorageRequirementDistributionRepository().get_distribution()
        )
        fraction = 0.0
        for container_length in ContainerLength:
            for storage_requirement in selected_storage_requirements:
                fraction += (
                    container_length_distribution[container_length]
                    * storage_requirement_distribution[container_length][
                        storage_requirement
                    ]
                )
        return fraction
