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


class RailGateThroughputAnalysis(AbstractAnalysis):
    """
    This analysis can be run after the synthetic data has been generated.
    It counts the TEU that arrive or depart by train for each time period
    (daily by default, optionally hourly, weekly, or monthly). The analysis returns a data structure that can be used for
    generating reports (e.g., in text or as a figure) as it is the case with
    :class:`.RailGateThroughputAnalysisReport`.
    """

    @classmethod
    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        cls,
        inbound: bool = True,
        outbound: bool = True,
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
        period: str = "day",
    ) -> dict[datetime.datetime, float]:
        """
        For each time period, the containers arriving or departing by train are summed up.
        Based on this, the required rail gate capacity in TEU can be deduced.

        Args:
            inbound: Whether to count containers which arrive by train
            outbound: Whether to count containers which depart by train
            start_date: When to start recording. Start with the earliest container if no date is provided.
            end_date: When to end recording. Stop with the latest container if no date is provided.
            period: The time period for aggregation: "hour", "day" (default), "week", or "month"

        Returns:
            The TEU moved through the rail gate for each time period,
            keyed by the beginning of the period.
        """
        assert inbound or outbound, "At least one of the two must be checked for"
        if period not in ("hour", "day", "week", "month"):
            raise ValueError(
                f"Invalid period '{period}'. Must be 'hour', 'day', 'week', or 'month'."
            )

        movements: list[tuple[datetime.datetime, float]] = []

        selected_containers = Container.select().where(
            (Container.delivered_by == ModeOfTransport.train)
            | (Container.picked_up_by == ModeOfTransport.train)
        )

        def _is_in_range(point_in_time: datetime.datetime) -> bool:
            return (start_date is None or point_in_time >= start_date) and (
                end_date is None or point_in_time <= end_date
            )

        container: Container
        for container in selected_containers:
            if inbound and container.delivered_by == ModeOfTransport.train:
                time_of_entering = container.get_arrival_time()
                if _is_in_range(time_of_entering):
                    movements.append((time_of_entering, container.occupied_teu))

            if outbound and container.picked_up_by == ModeOfTransport.train:
                time_of_leaving = container.get_departure_time()
                if _is_in_range(time_of_leaving):
                    movements.append((time_of_leaving, container.occupied_teu))

        if len(movements) == 0:
            return {}

        first_time = min(time for time, _ in movements)
        last_time = max(time for time, _ in movements)
        if start_date is not None:
            first_time = min(start_date, first_time)
        if end_date is not None:
            last_time = max(end_date, last_time)

        first_window = get_previous_period(period, get_period_start(period, first_time))
        last_window = get_next_period(period, get_period_start(period, last_time))

        rail_gate_throughput: dict[datetime.datetime, float] = {}
        window = first_window
        while window <= last_window:
            rail_gate_throughput[window] = 0
            window = get_next_period(period, window)

        for time, teu in movements:
            rail_gate_throughput[get_period_start(period, time)] += teu

        return rail_gate_throughput
