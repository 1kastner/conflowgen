from __future__ import annotations

import datetime
import typing

from conflowgen.application.services.average_container_dwell_time_calculator_service import (
    AverageContainerDwellTimeCalculatorService,
)
from conflowgen.application.services.inbound_and_outbound_vehicle_capacity_calculator_service import (
    InboundAndOutboundVehicleCapacityCalculatorService,
)
from conflowgen.application.services.truck_export_estimation_service import (
    get_truck_export_estimates,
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
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreview
from conflowgen.tools.time_windows import (
    get_hour_based_range,
    get_hour_based_time_window,
)


class YardCapacityPreview(AbstractPreview):
    """
    Preview the yard capacity required by the scheduled container flow.

    The preview uses scheduled vehicle arrivals, expected dwell times, and the estimated
    truck-delivered exports loaded onto scheduled vehicles. It does not create container
    instances and can be compared with :class:`.YardCapacityAnalysis`.
    """

    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
    ):
        self._mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ] | None = None
        super().__init__(
            start_date=start_date,
            end_date=end_date,
        )

    def update(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
    ) -> None:
        super().update(
            start_date=start_date,
            end_date=end_date,
        )
        DataSummariesCache.reset_cache()

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ],
    ) -> None:
        """
        Use a different mode of transport distribution for weighting the container dwell times
        and estimating truck-delivered exports. The stored distribution remains unchanged.

        Args:
            mode_of_transport_distribution: A mode of transport distribution to try out
        """
        self._mode_of_transport_distribution = validate_distribution_with_one_dependent_variable(
            mode_of_transport_distribution,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        DataSummariesCache.reset_cache()

    def _get_average_container_dwell_time(self) -> float:
        assert self.start_date is not None
        assert self.end_date is not None
        return AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time(
            self.start_date,
            self.end_date,
            mode_of_transport_distribution=self._mode_of_transport_distribution,
            delivering_vehicle_types=ModeOfTransport.get_scheduled_vehicles(),
        )

    def _get_export_estimates(self) -> dict[ModeOfTransport, tuple[float, float, float]]:
        """Return estimated export TEU, scheduled capacity, and dwell hours by pickup mode."""
        assert self.start_date is not None
        assert self.end_date is not None
        return get_truck_export_estimates(
            self.start_date, self.end_date, self._mode_of_transport_distribution
        )

    @DataSummariesCache.cache_result
    def get_average_used_yard_capacity(
        self,
        storage_requirement: str | typing.Collection | StorageRequirement = "all",
    ) -> float:
        """
        Estimate average yard occupancy in TEU without constructing an hourly time series.

        The estimate combines scheduled inbound TEU and truck-delivered export TEU,
        multiplied by their expected dwell times and divided by the scenario duration
        in hours. Truck exports are allocated across available scheduled pickup modes
        using the mode distribution and their vehicle capacities. Scheduled arrivals
        on both dates are included. This is an average estimate, not peak capacity.

        Args:
            storage_requirement: ``"all"``, a collection of storage requirements,
                or one storage requirement. The scheduled TEU are scaled by the expected
                TEU share of the selection; the dwell time is averaged over all requirements,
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
        exports = self._get_export_estimates()
        if scheduled_teu == 0 and not exports:
            return 0.0
        dwell_hours = self._get_average_container_dwell_time()
        duration_hours = (self.end_date - self.start_date).total_seconds() / 3600
        teu_fraction, _ = self._get_storage_fractions(
            self._get_selected_storage_requirements(storage_requirement)
        )
        export_teu_hours = sum(teu * hours for teu, _capacity, hours in exports.values())
        return (scheduled_teu * dwell_hours + export_teu_hours) * teu_fraction / duration_hours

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
                or one storage requirement. The result is restricted to the expected share
                of TEU and containers with the selected storage requirements.
            smoothen_peaks: Whether to omit the final departure time window.

        Truck-delivered exports are estimated from truck-bound imports, allocated
        by pickup mode and scheduled capacity, and placed in the yard before loading.
        Scheduled-to-scheduled containers are included only in their inbound stay.
        """
        return self._get_used_yard_capacity_over_time(
            storage_requirement, smoothen_peaks, self.start_date, self.end_date
        )

    def _get_used_yard_capacity_over_time(
        self, storage_requirement, smoothen_peaks, start_date, end_date, *, include_prior_arrivals=False
    ) -> UsedYardCapacityOverTime:
        if not Schedule.select().exists():
            return UsedYardCapacityOverTime(teu={}, containers={})

        average_dwell_time = max(self._get_average_container_dwell_time(), 0)
        exports = self._get_export_estimates()
        if include_prior_arrivals:
            start_date = (
                datetime.datetime.combine(start_date, datetime.time.min)
                - datetime.timedelta(hours=average_dwell_time)
            ).date()
            if exports:
                end_date = (
                    datetime.datetime.combine(end_date, datetime.time.max)
                    + datetime.timedelta(hours=max(hours for _teu, _capacity, hours in exports.values()))
                ).date()

        container_stays: list[
            tuple[datetime.datetime, datetime.datetime, float]
        ] = []
        selected_storage_requirements = self._get_selected_storage_requirements(
            storage_requirement
        )
        teu_fraction, container_fraction = self._get_storage_fractions(
            selected_storage_requirements
        )
        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                start_date,
                schedule.vehicle_arrives_at,
                end_date,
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
                        float(schedule.average_inbound_container_volume),
                    )
                )
                if schedule.vehicle_type in exports:
                    export_teu, mode_capacity, dwell_hours = exports[schedule.vehicle_type]
                    container_stays.append((
                        arrival - datetime.timedelta(hours=dwell_hours),
                        arrival,
                        export_teu * schedule.average_vehicle_capacity / mode_capacity,
                    ))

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
            time_window: round(teu / teu_factor * container_fraction)
            for time_window, teu in used_teu.items()
        }

        used_teu = {
            time_window: teu * teu_fraction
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
    def _get_storage_fractions(
        selected_storage_requirements: set[StorageRequirement],
    ) -> tuple[float, float]:
        """
        Returns:
            The share of the TEU and the share of the containers with the selected storage requirements.
        """
        if selected_storage_requirements == set(StorageRequirement):
            return 1.0, 1.0
        container_length_distribution = (
            ContainerLengthDistributionRepository().get_distribution()
        )
        storage_requirement_distribution = (
            StorageRequirementDistributionRepository().get_distribution()
        )
        teu_fraction = 0.0
        container_fraction = 0.0
        for container_length in ContainerLength:
            for storage_requirement in selected_storage_requirements:
                fraction = (
                    container_length_distribution[container_length]
                    * storage_requirement_distribution[container_length][
                        storage_requirement
                    ]
                )
                container_fraction += fraction
                teu_fraction += fraction * ContainerLength.get_teu_factor(container_length)
        teu_fraction /= ContainerLengthDistributionRepository.get_teu_factor()
        return teu_fraction, container_fraction
