from __future__ import annotations

import datetime

from conflowgen.analyses.abstract_analysis import AbstractAnalysis
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.tools.time_windows import (
    get_next_period,
    get_period_start,
    get_previous_period,
)


class TruckGateThroughputAnalysis(AbstractAnalysis):
    """
    This analysis can be run after the synthetic data has been generated.
    It counts the containers that enter or leave the terminal through the truck gate for each time period
    (hourly by default, optionally daily, weekly, or monthly). The analysis returns a data structure that can be used for
    generating reports (e.g., in text or as a figure) as it is the case with
    :class:`.TruckGateThroughputAnalysisReport`.
    """

    @classmethod
    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        cls,
        inbound: bool = True,
        outbound: bool = True,
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
        period: str = "hour",
    ) -> dict[datetime.datetime, float]:
        """
        For each time period, the trucks entering through the truck gate are counted.
        Based on this, the required truck gate capacity in boxes can be deduced.

        Args:
            inbound: Whether to check for trucks which deliver a container on their inbound journey
            outbound: Whether to check for trucks which pick up a container on their outbound journey
            start_date: When to start recording. Start with the earliest container if no date is provided.
            end_date: When to end recording. Stop with the latest container if no date is provided.
            period: The time period for aggregation: "hour" (default), "day", "week", or "month"

        Returns:
            The number of containers that pass through the truck gate for each time period,
            keyed by the beginning of the period.
        """
        assert inbound or outbound, "At least one of the two must be checked for"
        if period not in ("hour", "day", "week", "month"):
            raise ValueError(
                f"Invalid period '{period}'. Must be 'hour', 'day', 'week', or 'month'."
            )

        containers_that_pass_truck_gate: list[datetime.datetime] = []

        selected_containers = Container.select()

        selected_containers = selected_containers.where(
            (Container.delivered_by == ModeOfTransport.truck)
            | (Container.picked_up_by == ModeOfTransport.truck)
        )

        container: Container
        for container in selected_containers:
            if inbound:
                mode_of_transport_at_container_arrival: ModeOfTransport = (
                    container.delivered_by
                )
                if mode_of_transport_at_container_arrival == ModeOfTransport.truck:
                    time_of_entering = container.get_arrival_time()
                    if (start_date is None or time_of_entering >= start_date) and (
                        end_date is None or time_of_entering <= end_date
                    ):
                        containers_that_pass_truck_gate.append(time_of_entering)

            if outbound:
                mode_of_transport_at_container_departure: ModeOfTransport = (
                    container.picked_up_by
                )
                if mode_of_transport_at_container_departure == ModeOfTransport.truck:
                    time_of_leaving = container.get_departure_time()
                    if (start_date is None or time_of_leaving >= start_date) and (
                        end_date is None or time_of_leaving <= end_date
                    ):
                        containers_that_pass_truck_gate.append(time_of_leaving)

        if len(containers_that_pass_truck_gate) == 0:
            return {}

        first_arrival = min(containers_that_pass_truck_gate)
        last_pickup = max(containers_that_pass_truck_gate)
        if start_date is not None:
            first_arrival = min(start_date, first_arrival)
        if end_date is not None:
            last_pickup = max(end_date, last_pickup)

        first_window = get_previous_period(period, get_period_start(period, first_arrival))
        last_window = get_next_period(period, get_period_start(period, last_pickup))

        truck_gate_throughput: dict[datetime.datetime, float] = {}
        window = first_window
        while window <= last_window:
            truck_gate_throughput[window] = 0
            window = get_next_period(period, window)

        for time_of_container_crossing_truck_gate in containers_that_pass_truck_gate:
            time_window_of_container = get_period_start(
                period, time_of_container_crossing_truck_gate
            )
            truck_gate_throughput[time_window_of_container] += 1  # counted in boxes

        return truck_gate_throughput
