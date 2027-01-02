from __future__ import annotations

import datetime
import math
import statistics
import typing

import numpy as np

from conflowgen.api.mode_of_transport_distribution_manager import (
    ModeOfTransportDistributionManager,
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

    The preview uses the container dwell time distributions, scheduled vehicle
    arrivals, and the truck deliveries of export containers that arrive before the
    scheduled vehicles, but does not create container instances. It is therefore
    suitable as a pre-generation estimate and can be compared with
    :class:`.YardCapacityAnalysis`.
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

    @DataSummariesCache.cache_result
    def get_average_used_yard_capacity(
        self,
        storage_requirement: str | typing.Collection | StorageRequirement = "all",
    ) -> float:
        """
        Estimate the average yard occupancy in TEU based on the hourly estimates.

        The average is the mean of the hourly yard occupancy estimates of
        :meth:`get_used_yard_capacity_over_time`. Unlike the maximum of the hourly
        estimates, it accounts for ramp-up and ramp-down periods. It is an average
        estimate, not the peak capacity needed by the yard.

        Args:
            storage_requirement: ``"all"``, a collection of storage requirements,
                or one storage requirement. The result is restricted to the expected
                TEU share of the selection, consistent with
                :meth:`get_used_yard_capacity_over_time`.

        Returns:
            Expected average occupied yard capacity in TEU, or zero when no TEU are
            scheduled.
        """
        used_yard_capacity_over_time = self.get_used_yard_capacity_over_time(
            storage_requirement=storage_requirement
        )
        if not used_yard_capacity_over_time.teu:
            return 0.0
        return statistics.mean(used_yard_capacity_over_time.teu.values())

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

        Containers that trucks deliver for a scheduled vehicle (i.e., export
        containers) are expected to arrive before the scheduled vehicle: the expected
        share of these containers that is already in the yard is derived from the
        survival function of the respective dwell time distribution, evaluated
        backwards from the scheduled arrival. Container deliveries and pickups that
        involve no scheduled vehicle at all are still not covered.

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
        truck_delivered_export_distributions = (
            self._get_truck_delivered_export_distributions()
        )
        maximum_export_dwell_hours = {
            picked_up_by: max(distribution.maximum for _, distribution in weighted)
            for picked_up_by, (_, weighted) in truck_delivered_export_distributions.items()
        }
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
        first_arrival_window = get_hour_based_time_window(first_arrival)
        first_window = first_arrival_window - datetime.timedelta(hours=1)
        vehicle_types_that_pick_up_truck_delivered_containers = [
            vehicle_type
            for _, vehicle_type, _ in arrivals
            if vehicle_type in truck_delivered_export_distributions
        ]
        if vehicle_types_that_pick_up_truck_delivered_containers:
            # trucks deliver export containers before the scheduled vehicles arrive
            longest_export_dwell_hours = max(
                maximum_export_dwell_hours[vehicle_type]
                for vehicle_type in vehicle_types_that_pick_up_truck_delivered_containers
            )
            first_window = min(
                first_window,
                first_arrival_window
                - datetime.timedelta(hours=math.ceil(longest_export_dwell_hours) + 1),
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
        export_survival_functions: dict[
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

            truck_delivered_export_distribution = (
                truck_delivered_export_distributions.get(vehicle_type)
            )
            if truck_delivered_export_distribution is not None:
                truck_share, export_dwell_time_distributions = (
                    truck_delivered_export_distribution
                )
                export_key = (vehicle_type, arrival.time())
                export_survival_function = export_survival_functions.get(export_key)
                if export_survival_function is None:
                    offset_in_hours = (
                        (arrival - enter_window).total_seconds() / 3600
                    )
                    elapsed_hours = (
                        np.arange(
                            math.ceil(maximum_export_dwell_hours[vehicle_type]) + 2,
                            dtype=float,
                        )
                        + offset_in_hours
                    )
                    export_survival_function = np.zeros_like(elapsed_hours)
                    for weight, distribution in export_dwell_time_distributions:
                        export_survival_function += weight * (
                            1.0 - distribution.get_cdf(elapsed_hours)
                        )
                    export_survival_functions[export_key] = export_survival_function
                export_volume = teu * truck_share
                for hours_before_pickup, share_in_yard in enumerate(
                    export_survival_function
                ):
                    if share_in_yard <= 0:
                        break
                    if hours_before_pickup == 0 and smoothen_peaks:
                        # the containers are picked up in this time window
                        continue
                    time_window = enter_window - datetime.timedelta(
                        hours=hours_before_pickup
                    )
                    if time_window in used_teu:
                        used_teu[time_window] += export_volume * share_in_yard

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

    def _get_mode_of_transport_distribution(
        self,
    ) -> dict[ModeOfTransport, dict[ModeOfTransport, float]]:
        """
        Returns:
            The mode of transport distribution to use, i.e., the hypothesized one if
            one is set and the stored one otherwise.
        """
        if self._mode_of_transport_distribution is None:
            return (
                ModeOfTransportDistributionManager()
                .get_mode_of_transport_distribution()
            )
        return self._mode_of_transport_distribution

    def _get_storage_requirement_shares(self) -> dict[StorageRequirement, float]:
        """
        Returns:
            The share of the containers with the respective storage requirement.
        """
        container_length_distribution = (
            ContainerLengthDistributionRepository().get_distribution()
        )
        storage_requirement_distribution = (
            StorageRequirementDistributionRepository().get_distribution()
        )
        return {
            storage_requirement: sum(
                container_length_distribution[container_length]
                * storage_requirement_distribution[container_length][
                    storage_requirement
                ]
                for container_length in ContainerLength
            )
            for storage_requirement in StorageRequirement
        }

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
        mode_of_transport_distribution = self._get_mode_of_transport_distribution()
        storage_requirement_shares = self._get_storage_requirement_shares()
        dwell_time_distributions = (
            ContainerDwellTimeDistributionRepository().get_distributions()
        )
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

    def _get_truck_delivered_export_distributions(
        self,
    ) -> dict[
        ModeOfTransport,
        tuple[float, list[tuple[float, ContinuousDistribution]]],
    ]:
        """
        Returns:
            For each scheduled vehicle type that picks up containers delivered by
            trucks, the share of the picked up containers that is delivered by truck
            and the container dwell time distributions of these containers together
            with the share of the containers they apply to (based on the storage
            requirement). Vehicle types for which no containers are delivered by
            truck are omitted.
        """
        mode_of_transport_distribution = self._get_mode_of_transport_distribution()
        storage_requirement_shares = self._get_storage_requirement_shares()
        dwell_time_distributions = (
            ContainerDwellTimeDistributionRepository().get_distributions()
        )
        truck_delivered_export_distributions: dict[
            ModeOfTransport,
            tuple[float, list[tuple[float, ContinuousDistribution]]],
        ] = {}
        for picked_up_by in ModeOfTransport.get_scheduled_vehicles():
            total_share = sum(
                mode_of_transport_distribution[delivered_by][picked_up_by]
                for delivered_by in ModeOfTransport
            )
            if total_share <= 0:
                continue
            truck_share = (
                mode_of_transport_distribution[ModeOfTransport.truck][picked_up_by]
                / total_share
            )
            if truck_share <= 0:
                continue
            weighted = [
                (
                    share,
                    dwell_time_distributions[ModeOfTransport.truck][picked_up_by][
                        storage_requirement
                    ],
                )
                for storage_requirement, share in storage_requirement_shares.items()
                if share > 0
            ]
            if weighted:
                truck_delivered_export_distributions[picked_up_by] = (
                    truck_share,
                    weighted,
                )
        return truck_delivered_export_distributions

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
