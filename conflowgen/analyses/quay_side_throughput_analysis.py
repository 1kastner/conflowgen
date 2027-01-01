from __future__ import annotations

import datetime
import typing

from conflowgen.analyses.abstract_analysis import AbstractAnalysis
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.vehicle import LargeScheduledVehicle
from conflowgen.tools.scaling import validate_period
from conflowgen.tools.time_windows import (
    HOUR_TO_MONTH_PERIODS,
    get_next_period,
    get_period_start,
    get_previous_period,
)


class QuaySideThroughputAnalysis(AbstractAnalysis):
    """
    This analysis can be run after the synthetic data has been generated.
    It counts the containers that cross the quay side for each time period
    (weekly by default, optionally hourly, daily, or monthly). The analysis returns a data structure that can be used for
    generating reports (e.g., in text or as a figure) as it is the case with
    :class:`.QuaySideThroughputAnalysisReport`.
    """

    QUAY_SIDE_VEHICLES: typing.ClassVar[set[ModeOfTransport]] = {
        ModeOfTransport.deep_sea_vessel,
        ModeOfTransport.feeder,
        # barges are counted as hinterland here
    }

    @classmethod
    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        cls,
        inbound: bool = True,
        outbound: bool = True,
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
        period: str = "week",
    ) -> dict[datetime.datetime, float]:
        """
        For each time period, the containers crossing the quay are checked.
        Based on this, the required quay capacity in boxes can be deduced - it is the maximum of these values
        (based on all the assumptions, in reality an additional buffer might be reasonable to add).

        The rather coarse default time window is due to the fact that the discharging and loading process are not modelled.
        At this stage, as a simplification all containers arriving with a vessel are discharged at once and all containers
        departing with a vessel are loaded at once. This is smoothed by the larger time window.

        Args:
            inbound: Whether to check for vessels which deliver a container on their inbound journey
            outbound: Whether to check for vessels which pick up a container on their outbound journey
            start_date: The earliest quay crossing time to include, inclusive. No lower bound if :obj:`None`.
            end_date: The latest quay crossing time to include, inclusive. No upper bound if :obj:`None`.
            period: The time period for aggregation: "hour", "day", "week" (default), or "month"

        Returns:
            The number of containers that cross the quay side for each time period,
            keyed by the beginning of the period.
        """
        assert inbound or outbound, "At least one of the two must be checked for"
        validate_period(period, HOUR_TO_MONTH_PERIODS)

        containers_that_pass_quay_side: list[datetime.datetime] = []

        def within_bounds(crossing: datetime.datetime) -> bool:
            return (start_date is None or crossing >= start_date) and (end_date is None or crossing <= end_date)

        container: Container
        for container in Container.select():
            if inbound:
                mode_of_transport_at_container_arrival: ModeOfTransport = (
                    container.delivered_by
                )
                if mode_of_transport_at_container_arrival in cls.QUAY_SIDE_VEHICLES:
                    vehicle: LargeScheduledVehicle = (
                        container.delivered_by_large_scheduled_vehicle
                    )
                    time_of_container_crossing_quay_side = vehicle.scheduled_arrival
                    if within_bounds(time_of_container_crossing_quay_side):
                        containers_that_pass_quay_side.append(
                            time_of_container_crossing_quay_side
                        )

            if outbound:
                mode_of_transport_at_container_departure: ModeOfTransport = (
                    container.picked_up_by
                )
                if mode_of_transport_at_container_departure in cls.QUAY_SIDE_VEHICLES:
                    vehicle: LargeScheduledVehicle = (
                        container.picked_up_by_large_scheduled_vehicle
                    )
                    time_of_container_crossing_quay_side = vehicle.scheduled_arrival
                    if within_bounds(time_of_container_crossing_quay_side):
                        containers_that_pass_quay_side.append(
                            time_of_container_crossing_quay_side
                        )

        if len(containers_that_pass_quay_side) == 0:
            return {}

        first_arrival = min(containers_that_pass_quay_side)
        last_pickup = max(containers_that_pass_quay_side)

        first_window = get_previous_period(period, get_period_start(period, first_arrival))
        last_window = get_next_period(period, get_period_start(period, last_pickup))

        quay_side_throughput: dict[datetime.datetime, float] = {}
        window = first_window
        while window <= last_window:
            quay_side_throughput[window] = 0
            window = get_next_period(period, window)

        for time_of_container_crossing_quay_side in containers_that_pass_quay_side:
            time_window_of_container = get_period_start(
                period, time_of_container_crossing_quay_side
            )
            quay_side_throughput[time_window_of_container] += 1  # counted in boxes

        return quay_side_throughput
