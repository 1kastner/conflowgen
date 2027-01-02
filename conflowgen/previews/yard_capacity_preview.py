from __future__ import annotations

import datetime
import math
import typing

import numpy as np

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
)
from conflowgen.application.services.average_container_dwell_time_calculator_service import (
    AverageContainerDwellTimeCalculatorService,
)
from conflowgen.application.services.inbound_and_outbound_vehicle_capacity_calculator_service import (
    InboundAndOutboundVehicleCapacityCalculatorService,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import UsedYardCapacityOverTime
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_repositories.container_dwell_time_distribution_repository import (
    ContainerDwellTimeDistributionRepository,
)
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
from conflowgen.tools.continuous_distribution import ContinuousDistribution
from conflowgen.tools.time_windows import (
    get_hour_based_range,
    get_hour_based_time_window,
)


class YardCapacityPreview(AbstractPreview):
    """
    Preview the yard capacity required by the scheduled container flow.

    The preview uses the container dwell time distributions and scheduled vehicle
    arrivals, but does not create container instances. It is therefore suitable as a
    pre-generation estimate and can be compared with :class:`.YardCapacityAnalysis`.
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
        Use a different mode of transport distribution for weighting the container dwell times.
        The stored distribution remains unchanged.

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
        if self._mode_of_transport_distribution is None:
            return ContainerDwellTimeDistributionManager.get_average_container_dwell_time(
                self.start_date, self.end_date
            )
        return AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time(
            self.start_date,
            self.end_date,
            mode_of_transport_distribution=self._mode_of_transport_distribution,
        )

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
        if scheduled_teu == 0:
            return 0.0
        dwell_hours = self._get_average_container_dwell_time()
        duration_hours = (self.end_date - self.start_date).total_seconds() / 3600
        teu_fraction, _ = self._get_storage_fractions(
            self._get_selected_storage_requirements(storage_requirement)
        )
        return scheduled_teu * teu_fraction * dwell_hours / duration_hours

    @DataSummariesCache.cache_result
    def get_used_yard_capacity_over_time(
        self,
        storage_requirement: str | typing.Collection | StorageRequirement = "all",
        smoothen_peaks: bool = True,
    ) -> UsedYardCapacityOverTime:
        """
        Estimate the yard occupancy in TEU and containers for each hour.

        Instead of assuming that every container stays for exactly the average container
        dwell time, the expected occupancy is derived from the stored container dwell
        time distributions: the expected share of the delivered containers that is still
        in the yard after a given number of hours is the survival function of the
        dwell time distribution, i.e., one minus its cumulative distribution function
        (CDF). This way, e.g., a clipped lognormal dwell time distribution leads to a
        gradual decay of the yard occupancy instead of a sudden drop.

        Args:
            storage_requirement: ``"all"``, a collection of storage requirements,
                or one storage requirement. The result is restricted to the expected share
                of TEU and containers with the selected storage requirements.
            smoothen_peaks: Whether to omit the final time window of the horizon.
        """
        if not Schedule.select().exists():
            return UsedYardCapacityOverTime(teu={}, containers={})

        weighted_dwell_time_distributions = (
            self._get_weighted_dwell_time_distributions()
        )
        maximum_dwell_hours = {
            delivered_by: max(distribution.maximum for _, distribution in weighted)
            for delivered_by, weighted in weighted_dwell_time_distributions.items()
        }

        selected_storage_requirements = self._get_selected_storage_requirements(
            storage_requirement
        )
        teu_fraction, container_fraction = self._get_storage_fractions(
            selected_storage_requirements
        )

        arrivals: list[tuple[datetime.datetime, ModeOfTransport, float]] = []
        for schedule in Schedule.select():
            vehicle_arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            for arrival in vehicle_arrivals:
                arrivals.append(
                    (
                        arrival,
                        schedule.vehicle_type,
                        float(schedule.average_inbound_container_volume),
                    )
                )

        if not arrivals:
            return UsedYardCapacityOverTime(teu={}, containers={})

        first_arrival = min(arrival for arrival, _, _ in arrivals)
        latest_arrival = max(arrival for arrival, _, _ in arrivals)
        longest_dwell_hours = max(
            maximum_dwell_hours[vehicle_type] for _, vehicle_type, _ in arrivals
        )
        first_window = get_hour_based_time_window(first_arrival) - datetime.timedelta(
            hours=1
        )
        last_window = get_hour_based_time_window(latest_arrival) + datetime.timedelta(
            hours=math.ceil(longest_dwell_hours) + 1
        )
        time_windows = get_hour_based_range(
            first_window,
            last_window,
            include_end=not smoothen_peaks,
        )
        used_teu = {time_window: 0.0 for time_window in time_windows}
        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()

        survival_functions: dict[
            tuple[ModeOfTransport, datetime.time], np.ndarray
        ] = {}
        for arrival, vehicle_type, teu in arrivals:
            enter_window = get_hour_based_time_window(arrival)
            key = (vehicle_type, arrival.time())
            survival_function = survival_functions.get(key)
            if survival_function is None:
                offset_in_hours = (enter_window - arrival).total_seconds() / 3600
                elapsed_hours = np.arange(
                    math.ceil(maximum_dwell_hours[vehicle_type]) + 2, dtype=float
                ) + offset_in_hours
                survival_function = np.zeros_like(elapsed_hours)
                for weight, distribution in weighted_dwell_time_distributions[vehicle_type]:
                    survival_function += weight * (
                        1.0 - distribution.get_cdf(elapsed_hours)
                    )
                survival_functions[key] = survival_function
            for hours_since_arrival, share_in_yard in enumerate(survival_function):
                if share_in_yard <= 0:
                    break
                time_window = enter_window + datetime.timedelta(
                    hours=hours_since_arrival
                )
                if time_window in used_teu:
                    used_teu[time_window] += teu * share_in_yard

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

    def _get_weighted_dwell_time_distributions(
        self,
    ) -> dict[ModeOfTransport, list[tuple[float, ContinuousDistribution]]]:
        """
        Returns:
            For each scheduled delivering vehicle type, the stored container dwell time
            distributions together with the share of the delivered containers they apply
            to. The weights of the distributions of one delivering vehicle type sum up
            to one.
        """
        if self._mode_of_transport_distribution is None:
            mode_of_transport_distribution = (
                ModeOfTransportDistributionManager()
                .get_mode_of_transport_distribution()
            )
        else:
            mode_of_transport_distribution = self._mode_of_transport_distribution
        container_length_distribution = (
            ContainerLengthDistributionRepository().get_distribution()
        )
        storage_requirement_distribution = (
            StorageRequirementDistributionRepository().get_distribution()
        )
        dwell_time_distributions = (
            ContainerDwellTimeDistributionRepository().get_distributions()
        )
        storage_requirement_shares = {
            storage_requirement: sum(
                container_length_distribution[container_length]
                * storage_requirement_distribution[container_length][
                    storage_requirement
                ]
                for container_length in ContainerLength
            )
            for storage_requirement in StorageRequirement
        }
        weighted_dwell_time_distributions: dict[
            ModeOfTransport, list[tuple[float, ContinuousDistribution]]
        ] = {}
        for delivered_by in ModeOfTransport.get_scheduled_vehicles():
            weighted: list[tuple[float, ContinuousDistribution]] = []
            for picked_up_by in ModeOfTransport:
                for storage_requirement in StorageRequirement:
                    weight = (
                        mode_of_transport_distribution[delivered_by][picked_up_by]
                        * storage_requirement_shares[storage_requirement]
                    )
                    if weight > 0:
                        weighted.append(
                            (
                                weight,
                                dwell_time_distributions[delivered_by][
                                    picked_up_by
                                ][storage_requirement],
                            )
                        )
            if weighted:
                weighted_dwell_time_distributions[delivered_by] = weighted
        return weighted_dwell_time_distributions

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
