from __future__ import annotations

import datetime

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.application.services.truck_export_estimation_service import (
    get_truck_export_estimates,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_repositories.container_dwell_time_distribution_repository import (
    ContainerDwellTimeDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.storage_requirement_distribution_repository import (
    StorageRequirementDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.truck_arrival_distribution_repository import (
    TruckArrivalDistributionRepository,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.tools.scaling import validate_period, validate_throughput_unit
from conflowgen.tools.time_windows import (
    DAY_WEEK_MONTH_PERIODS,
    get_next_period,
    get_period_start,
)
from conflowgen.tools.truck_arrival_probabilities import (
    get_expected_truck_arrival_slots,
)


class YardThroughputPreview(AbstractPreviewWithTransportationBuffer):
    """
    This preview estimates the yard throughput (in TEU by default or containers) for each
    time period (daily by default, optionally weekly or monthly) before data generation.

    Scheduled inbound containers enter the yard at vehicle arrival. Truck pickups and
    deliveries are distributed using dwell-time and weekly truck-arrival probabilities.
    Departures by scheduled vehicles use an average dwell time.
    Truck-delivered exports are estimated from truck-bound imports and allocated to scheduled vehicles.
    Scheduled-to-scheduled containers are included only in their inbound stay.
    The result can be used by :class:`.YardThroughputPreviewReport`.
    """

    def __init__(
        self, start_date: datetime.date, end_date: datetime.date, transportation_buffer: float
    ):
        self._mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ] | None = None
        super().__init__(start_date, end_date, transportation_buffer)

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[ModeOfTransport, dict[ModeOfTransport, float]],
    ) -> None:
        """
        Use a different mode distribution to estimate truck exports without changing stored inputs.

        Args:
            mode_of_transport_distribution: A mode of transport distribution to try out
        """
        validated_distribution = validate_distribution_with_one_dependent_variable(
            mode_of_transport_distribution,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        self._mode_of_transport_distribution = {
            delivered: {
                picked_up: validated_distribution[delivered][picked_up] for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        DataSummariesCache.reset_cache()

    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        self,
        direction: str = "both",
        period: str = "day",
        unit: str = "teu",
        start_time: datetime.datetime | None = None,
        end_time: datetime.datetime | None = None,
    ) -> dict[datetime.datetime, float]:
        """
        For each time period, the containers entering or leaving the yard are estimated.
        Based on this, the yard throughput can be deduced and extrapolated to monthly or annual figures.

        Args:
            direction: Which direction(s) to estimate: "both" (default), "inbound", or "outbound".
                "inbound" estimates containers entering the yard (arriving at the terminal).
                "outbound" estimates containers leaving the yard (departing from the terminal).
                "both" estimates both inbound and outbound moves.
            period: The time period for aggregation: "day" (default), "week", or "month"
            unit: The unit to report: "teu" (default) or "containers".
            start_time: Inclusive earliest move time, or :obj:`None` for no lower bound.
            end_time: Inclusive latest move time, or :obj:`None` for no upper bound.

        Returns:
            Estimated TEU or container moves for each time period, keyed by its beginning.
            Container estimates use the average TEU factor from the container length distribution.
        """
        if direction not in ("both", "inbound", "outbound"):
            raise ValueError(f"Invalid direction '{direction}'. Must be 'both', 'inbound', or 'outbound'.")
        validate_period(period, DAY_WEEK_MONTH_PERIODS)
        validate_throughput_unit(unit)
        if start_time is not None and end_time is not None and start_time > end_time:
            raise ValueError("The start time must not be after the end time.")

        assert self.start_date is not None
        assert self.end_date is not None
        return self._get_throughput_over_time(
            direction, period, self.start_date, self.end_date, unit=unit, start_time=start_time, end_time=end_time
        )

    def _get_throughput_over_time(
        self, direction, period, start_date, end_date, *, include_prior_arrivals=False, unit="teu",
        start_time=None, end_time=None,
    ) -> dict[datetime.datetime, float]:
        assert self.start_date is not None
        assert self.end_date is not None

        inbound = direction in ("both", "inbound")
        outbound = direction in ("both", "outbound")

        if not Schedule.select().exists():
            return {}

        teu_factor = ContainerLengthDistributionRepository.get_teu_factor() if unit == "containers" else 1.0
        average_dwell_time_hours = ContainerDwellTimeDistributionManager.get_average_container_dwell_time(
            self.start_date, self.end_date
        )
        average_dwell_time = datetime.timedelta(hours=average_dwell_time_hours)
        exports = get_truck_export_estimates(
            self.start_date, self.end_date, self._mode_of_transport_distribution
        )
        distribution = self._mode_of_transport_distribution
        if distribution is None:
            distribution = ModeOfTransportDistributionRepository.get_distribution()
        dwell_distributions = ContainerDwellTimeDistributionRepository.get_distributions()
        lengths = ContainerLengthDistributionRepository.get_distribution()
        storage = StorageRequirementDistributionRepository.get_distribution()
        storage_weights = {
            requirement: sum(
                lengths[length] * storage[length][requirement]
                * (ContainerLength.get_teu_factor(length) if unit == "teu" else 1)
                for length in ContainerLength
            )
            for requirement in StorageRequirement
        }
        if unit == "teu":
            total_weight = sum(storage_weights.values())
            storage_weights = {key: value / total_weight for key, value in storage_weights.items()}
        weekly_fractions = TruckArrivalDistributionRepository.get_distribution()
        if include_prior_arrivals and outbound:
            max_pickup_hours = max(
                dwell_distributions[mode][ModeOfTransport.truck][requirement].maximum
                for mode in ModeOfTransport.get_scheduled_vehicles()
                for requirement in StorageRequirement
            )
            start_date = (
                datetime.datetime.combine(start_date, datetime.time.min)
                - datetime.timedelta(hours=max(average_dwell_time_hours, max_pickup_hours))
            ).date()
        if include_prior_arrivals and inbound and exports:
            max_delivery_hours = max(
                dwell_distributions[ModeOfTransport.truck][mode][requirement].maximum
                for mode in exports for requirement in StorageRequirement
            )
            end_date = (
                datetime.datetime.combine(end_date, datetime.time.max)
                + datetime.timedelta(hours=max_delivery_hours)
            ).date()

        throughput: dict[datetime.datetime, float] = {}

        def add_move(time: datetime.datetime, volume: float) -> None:
            if (start_time is None or time >= start_time) and (end_time is None or time <= end_time):
                window = get_period_start(period, time)
                throughput[window] = throughput.get(window, 0.0) + volume

        def add_truck_moves(anchor, delivered_by, picked_up_by, volume, *, delivery):
            if not volume:
                return
            for requirement, fraction in storage_weights.items():
                if not fraction:
                    continue
                slots, duration = get_expected_truck_arrival_slots(
                    anchor, dwell_distributions[delivered_by][picked_up_by][requirement],
                    weekly_fractions, delivery=delivery,
                )
                for slot, probability in slots.items():
                    slot_end = slot + duration
                    clipped_start = max(slot, start_time) if start_time is not None else slot
                    clipped_end = min(slot_end, end_time) if end_time is not None else slot_end
                    current = clipped_start
                    while current < clipped_end:
                        window = get_period_start(period, current)
                        next_time = min(clipped_end, get_next_period(period, window))
                        portion = (next_time - current) / duration
                        throughput[window] = throughput.get(window, 0.0) + volume * fraction * probability * portion
                        current = next_time

        schedule: Schedule
        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                start_date,
                schedule.vehicle_arrives_at,
                end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            estimated_volume = schedule.average_inbound_container_volume / teu_factor
            for arrival in arrivals:
                if inbound:
                    add_move(arrival, estimated_volume)
                if outbound:
                    truck_fraction = distribution[schedule.vehicle_type][ModeOfTransport.truck]
                    add_truck_moves(
                        arrival, schedule.vehicle_type, ModeOfTransport.truck,
                        estimated_volume * truck_fraction, delivery=False,
                    )
                    remaining = estimated_volume * (1 - truck_fraction)
                    if remaining:
                        add_move(arrival + average_dwell_time, remaining)
                if schedule.vehicle_type in exports:
                    export_teu, mode_capacity, _dwell_hours = exports[schedule.vehicle_type]
                    export_volume = export_teu * schedule.average_vehicle_capacity / mode_capacity / teu_factor
                    if inbound:
                        add_truck_moves(
                            arrival, ModeOfTransport.truck, schedule.vehicle_type, export_volume, delivery=True,
                        )
                    if outbound:
                        add_move(arrival, export_volume)

        if not throughput:
            return {}

        window = min(throughput)
        last_window = max(throughput)
        while window <= last_window:
            throughput.setdefault(window, 0.0)
            window = get_next_period(period, window)
        return dict(sorted(throughput.items()))

    @DataSummariesCache.cache_result
    def get_average_throughput(self, period: str = "day", unit: str = "teu") -> float:
        """
        Estimate the average yard throughput per time period.

        This is a quick estimate computed from scheduled inbound volume and estimated
        truck-delivered export volume, each counted once, divided by the number of
        periods in the scenario duration.

        Args:
            period: The time period for the average: "day" (default), "week", or "month"
            unit: The unit to report: "teu" (default) or "containers".

        Returns:
            The estimated average TEU or containers per period, or 0.0 if no schedules exist.
        """
        validate_period(period, DAY_WEEK_MONTH_PERIODS)
        validate_throughput_unit(unit)

        assert self.start_date is not None
        assert self.end_date is not None

        if not Schedule.select().exists():
            return 0.0

        total_teu = 0
        schedule: Schedule
        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            total_teu += len(arrivals) * schedule.average_inbound_container_volume

        exports = get_truck_export_estimates(
            self.start_date, self.end_date, self._mode_of_transport_distribution
        )
        total_teu += sum(teu for teu, _capacity, _hours in exports.values())

        if total_teu == 0:
            return 0.0

        total_volume = (
            total_teu / ContainerLengthDistributionRepository.get_teu_factor()
            if unit == "containers" else total_teu
        )

        duration_days = (self.end_date - self.start_date).days
        if period == "day":
            num_periods = duration_days
        elif period == "week":
            num_periods = duration_days / 7
        else:  # month
            num_periods = duration_days / 30.44  # average days per month

        if num_periods <= 0:
            return 0.0

        return total_volume / num_periods
