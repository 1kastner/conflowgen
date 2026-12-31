from __future__ import annotations

import datetime
import typing

from conflowgen.analyses.abstract_analysis import (
    AbstractAnalysis,
    get_week_based_time_window,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import FlowDirection
from conflowgen.domain_models.container import Container
from conflowgen.tools import hashable


def _get_day_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    return point_in_time.replace(hour=0, minute=0, second=0, microsecond=0)


def _get_month_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    return point_in_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _get_period_start(period: str, point_in_time: datetime.datetime) -> datetime.datetime:
    if period == "day":
        return _get_day_based_time_window(point_in_time)
    if period == "week":
        monday = get_week_based_time_window(point_in_time)
        return datetime.datetime.combine(monday, datetime.time())
    if period == "month":
        return _get_month_based_time_window(point_in_time)
    raise ValueError(f"Invalid period '{period}'. Must be 'day', 'week', or 'month'.")


def _get_next_period(period: str, period_start: datetime.datetime) -> datetime.datetime:
    if period == "day":
        return period_start + datetime.timedelta(days=1)
    if period == "week":
        return period_start + datetime.timedelta(weeks=1)
    if period == "month":
        # Add one month
        if period_start.month == 12:
            return period_start.replace(year=period_start.year + 1, month=1)
        return period_start.replace(month=period_start.month + 1)
    raise ValueError(f"Invalid period '{period}'. Must be 'day', 'week', or 'month'.")


class YardThroughputAnalysis(AbstractAnalysis):
    """
    This analysis can be run after the synthetic data has been generated.
    It counts the containers that enter or leave the yard for each time period (daily by default,
    optionally weekly or monthly). The analysis returns a data structure that can be used for
    generating reports (e.g., in text or as a figure) as it is the case with
    :class:`.YardThroughputAnalysisReport`.
    """

    @staticmethod
    def _normalize_flow_direction(
        flow_direction: str | FlowDirection | typing.Collection[FlowDirection],
    ) -> set[FlowDirection] | None:
        """Normalize the flow_direction filter to a set of FlowDirection enums (None means "all")."""
        if flow_direction == "all":
            return None

        def _to_enum(value: str | FlowDirection) -> FlowDirection:
            if isinstance(value, FlowDirection):
                return value
            matched = [fd for fd in FlowDirection if fd.value == value]
            if not matched:
                raise ValueError(
                    f"Invalid flow_direction value '{value}'. Valid values: {[fd.value for fd in FlowDirection]}"
                )
            return matched[0]

        if hashable(flow_direction):
            return {_to_enum(flow_direction)}
        return {_to_enum(fd) for fd in flow_direction}

    @classmethod
    @DataSummariesCache.cache_result
    def get_throughput_over_time(
        cls,
        direction: str = "both",
        period: str = "day",
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
        flow_direction: str | FlowDirection | typing.Collection[FlowDirection] = "all",
    ) -> dict[datetime.datetime, int]:
        """
        For each time period, the containers entering or leaving the yard are counted.
        Based on this, the yard throughput can be deduced and extrapolated to monthly or annual figures.

        Args:
            direction: Which direction(s) to count: "both" (default), "inbound", or "outbound".
                "inbound" counts containers entering the yard (arriving at the terminal).
                "outbound" counts containers leaving the yard (departing from the terminal).
                "both" counts both inbound and outbound movements.
            period: The time period for aggregation: "day" (default), "week", or "month"
            start_date: When to start recording. Start with the earliest container if no date is provided.
            end_date: When to end recording. Stop with the latest container if no date is provided.
            flow_direction: Filter containers by their flow direction. One of:
                ``"all"`` (default, no filtering),
                a single :class:`FlowDirection` enum value (or its string value, e.g., ``"import"``),
                or a collection of :class:`FlowDirection` enum values.

        Returns:
            The number of containers that pass through the yard for each time period,
            keyed by the beginning of the period.
        """
        if direction not in ("both", "inbound", "outbound"):
            raise ValueError(f"Invalid direction '{direction}'. Must be 'both', 'inbound', or 'outbound'.")
        if period not in ("day", "week", "month"):
            raise ValueError(f"Invalid period '{period}'. Must be 'day', 'week', or 'month'.")

        inbound = direction in ("both", "inbound")
        outbound = direction in ("both", "outbound")

        allowed_flow_directions = cls._normalize_flow_direction(flow_direction)

        movements: list[datetime.datetime] = []

        selected_containers = Container.select()

        def _is_in_range(point_in_time: datetime.datetime) -> bool:
            return (start_date is None or point_in_time >= start_date) and (
                end_date is None or point_in_time <= end_date
            )

        def _matches_flow_direction(container: Container) -> bool:
            if allowed_flow_directions is None:
                return True
            return container.flow_direction in allowed_flow_directions

        container: Container
        for container in selected_containers:
            if not _matches_flow_direction(container):
                continue
            if inbound:
                time_of_entering = container.get_arrival_time()
                if _is_in_range(time_of_entering):
                    movements.append(time_of_entering)

            if outbound:
                time_of_leaving = container.get_departure_time()
                if _is_in_range(time_of_leaving):
                    movements.append(time_of_leaving)

        if len(movements) == 0:
            return {}

        first_time = min(movements)
        last_time = max(movements)
        if start_date is not None:
            first_time = min(start_date, first_time)
        if end_date is not None:
            last_time = max(end_date, last_time)

        first_window = _get_period_start(period, first_time)
        last_window = _get_period_start(period, last_time)

        throughput: dict[datetime.datetime, int] = {}
        window = first_window
        while window <= last_window:
            throughput[window] = 0
            window = _get_next_period(period, window)

        for time in movements:
            throughput[_get_period_start(period, time)] += 1

        return throughput
