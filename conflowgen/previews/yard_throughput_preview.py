from __future__ import annotations

import datetime

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.tools.time_windows import get_next_period, get_period_start


class YardThroughputPreview(AbstractPreviewWithTransportationBuffer):
    """
    This preview estimates the yard throughput (in boxes) for each time period (daily by default,
    optionally weekly or monthly) before the synthetic data has been generated.

    The estimate is based on the scheduled vehicle arrivals and their average inbound container volumes.
    Containers are assumed to enter the yard at the scheduled arrival time and to leave the yard
    after the average container dwell time. The preview returns a data structure that can be used
    for generating reports (e.g., in text or as a figure) as it is the case with
    :class:`.YardThroughputPreviewReport`.

    Please be aware that only scheduled vehicles are considered. Unscheduled truck deliveries
    and pickups are not included in this estimate.
    """

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[ModeOfTransport, dict[ModeOfTransport, float]],
    ) -> None:
        """
        This preview currently does not use the mode of transport distribution.
        The method is implemented to satisfy the abstract base class interface.

        Args:
            mode_of_transport_distribution: A mode of transport distribution to try out
        """
        validate_distribution_with_one_dependent_variable(
            mode_of_transport_distribution,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        DataSummariesCache.reset_cache()

    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        self,
        direction: str = "both",
        period: str = "day",
    ) -> dict[datetime.datetime, float]:
        """
        For each time period, the containers entering or leaving the yard are estimated.
        Based on this, the yard throughput can be deduced and extrapolated to monthly or annual figures.

        Args:
            direction: Which direction(s) to estimate: "both" (default), "inbound", or "outbound".
                "inbound" estimates containers entering the yard (arriving at the terminal).
                "outbound" estimates containers leaving the yard (departing from the terminal).
                "both" estimates both inbound and outbound movements.
            period: The time period for aggregation: "day" (default), "week", or "month"

        Returns:
            The estimated number of containers (boxes) that pass through the yard for each time period,
            keyed by the beginning of the period. The values are floats because the estimate
            is based on average TEU volumes and average dwell times.
        """
        if direction not in ("both", "inbound", "outbound"):
            raise ValueError(f"Invalid direction '{direction}'. Must be 'both', 'inbound', or 'outbound'.")
        if period not in ("day", "week", "month"):
            raise ValueError(f"Invalid period '{period}'. Must be 'day', 'week', or 'month'.")

        assert self.start_date is not None
        assert self.end_date is not None

        inbound = direction in ("both", "inbound")
        outbound = direction in ("both", "outbound")

        if not Schedule.select().exists():
            return {}

        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()
        average_dwell_time_hours = ContainerDwellTimeDistributionManager.get_average_container_dwell_time(
            self.start_date, self.end_date
        )
        average_dwell_time = datetime.timedelta(hours=average_dwell_time_hours)

        # Collect estimated box movements: (time, number_of_boxes)
        movements: list[tuple[datetime.datetime, float]] = []

        schedule: Schedule
        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            # Convert TEU to boxes using the average TEU factor
            estimated_boxes = schedule.average_inbound_container_volume / teu_factor
            for arrival in arrivals:
                if inbound:
                    movements.append((arrival, estimated_boxes))
                if outbound:
                    movements.append((arrival + average_dwell_time, estimated_boxes))

        if len(movements) == 0:
            return {}

        first_time = min(movement[0] for movement in movements)
        last_time = max(movement[0] for movement in movements)

        first_window = get_period_start(period, first_time)
        last_window = get_period_start(period, last_time)

        throughput: dict[datetime.datetime, float] = {}
        window = first_window
        while window <= last_window:
            throughput[window] = 0.0
            window = get_next_period(period, window)

        for time, boxes in movements:
            throughput[get_period_start(period, time)] += boxes

        return throughput

    @DataSummariesCache.cache_result
    def get_average_throughput(self, period: str = "day") -> float:
        """
        Estimate the average yard throughput (in boxes) per time period.

        This is a quick estimate computed as the total scheduled inbound volume (in boxes)
        divided by the number of periods in the scenario duration. It provides a smoothed
        average that can be shown as a horizontal line alongside the time series.

        Args:
            period: The time period for the average: "day" (default), "week", or "month"

        Returns:
            The estimated average number of boxes per period, or 0.0 if no schedules exist.
        """
        if period not in ("day", "week", "month"):
            raise ValueError(f"Invalid period '{period}'. Must be 'day', 'week', or 'month'.")

        assert self.start_date is not None
        assert self.end_date is not None

        if not Schedule.select().exists():
            return 0.0

        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()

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

        if total_teu == 0:
            return 0.0

        total_boxes = total_teu / teu_factor

        duration_days = (self.end_date - self.start_date).days
        if period == "day":
            num_periods = duration_days
        elif period == "week":
            num_periods = duration_days / 7
        else:  # month
            num_periods = duration_days / 30.44  # average days per month

        if num_periods <= 0:
            return 0.0

        return total_boxes / num_periods
