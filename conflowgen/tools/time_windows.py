"""
Utility functions for working with time windows, periods, and ranges.

These functions help aggregate events (e.g., container movements) into
time-based buckets such as hours, days, weeks, or months.
"""

from __future__ import annotations

import datetime

SECONDS_IN_WEEK = 604800
DAY_WEEK_MONTH_PERIODS = ("day", "week", "month")
HOUR_TO_MONTH_PERIODS = ("hour", *DAY_WEEK_MONTH_PERIODS)


def get_hour_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the hour for the given point in time.

    Args:
        point_in_time: The point in time to get the hour window for.

    Returns:
        The datetime at the start of the same hour (minutes, seconds, microseconds set to zero).
    """
    return point_in_time.replace(minute=0, second=0, microsecond=0)


def get_day_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the day (midnight) for the given point in time.

    Args:
        point_in_time: The point in time to get the day window for.

    Returns:
        The datetime at midnight of the same day.
    """
    return point_in_time.replace(hour=0, minute=0, second=0, microsecond=0)


def get_week_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the week (Monday at midnight) for the given point in time.

    Args:
        point_in_time: The point in time to get the week window for.

    Returns:
        The datetime at midnight of the Monday of the same week.
    """
    monday = point_in_time.date() - datetime.timedelta(days=point_in_time.weekday())
    return datetime.datetime.combine(monday, datetime.time())


def get_week_based_date(point_in_time: datetime.datetime) -> datetime.date:
    """
    Returns the date of the Monday of the week containing the given point in time.

    This is a date-based variant useful when working with date keys rather than datetimes.

    Args:
        point_in_time: The point in time to get the week date for.

    Returns:
        The date of the Monday of the same week.
    """
    hour_window = get_hour_based_time_window(point_in_time)
    monday_of_its_week = (hour_window - datetime.timedelta(days=hour_window.weekday())).date()
    return monday_of_its_week


def get_month_based_time_window(point_in_time: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the month for the given point in time.

    Args:
        point_in_time: The point in time to get the month window for.

    Returns:
        The datetime at midnight on the first day of the same month.
    """
    return point_in_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def get_period_start(period: str, point_in_time: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the period (hour, day, week, or month) containing the given point in time.

    Args:
        period: The period type: "hour", "day", "week", or "month".
        point_in_time: The point in time to get the period start for.

    Returns:
        The datetime at the start of the respective period.

    Raises:
        ValueError: If the period is not "hour", "day", "week", or "month".
    """
    if period == "hour":
        return get_hour_based_time_window(point_in_time)
    if period == "day":
        return get_day_based_time_window(point_in_time)
    if period == "week":
        return get_week_based_time_window(point_in_time)
    if period == "month":
        return get_month_based_time_window(point_in_time)
    raise ValueError(f"Invalid period '{period}'. Must be 'hour', 'day', 'week', or 'month'.")


def get_next_period(period: str, period_start: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the next period after the given period start.

    Args:
        period: The period type: "hour", "day", "week", or "month".
        period_start: The start of the current period.

    Returns:
        The datetime at the start of the next period.

    Raises:
        ValueError: If the period is not "hour", "day", "week", or "month".
    """
    if period == "hour":
        return period_start + datetime.timedelta(hours=1)
    if period == "day":
        return period_start + datetime.timedelta(days=1)
    if period == "week":
        return period_start + datetime.timedelta(weeks=1)
    if period == "month":
        if period_start.month == 12:
            return period_start.replace(year=period_start.year + 1, month=1)
        return period_start.replace(month=period_start.month + 1)
    raise ValueError(f"Invalid period '{period}'. Must be 'hour', 'day', 'week', or 'month'.")


def get_previous_period(period: str, period_start: datetime.datetime) -> datetime.datetime:
    """
    Returns the start of the previous period before the given period start.

    Args:
        period: The period type: "hour", "day", "week", or "month".
        period_start: The start of the current period.

    Returns:
        The datetime at the start of the previous period.

    Raises:
        ValueError: If the period is not "hour", "day", "week", or "month".
    """
    if period == "hour":
        return period_start - datetime.timedelta(hours=1)
    if period == "day":
        return period_start - datetime.timedelta(days=1)
    if period == "week":
        return period_start - datetime.timedelta(weeks=1)
    if period == "month":
        if period_start.month == 1:
            return period_start.replace(year=period_start.year - 1, month=12)
        return period_start.replace(month=period_start.month - 1)
    raise ValueError(f"Invalid period '{period}'. Must be 'hour', 'day', 'week', or 'month'.")


def get_hour_based_range(
    start: datetime.datetime, end: datetime.datetime, include_end: bool
) -> list[datetime.datetime]:
    """
    Returns a list of datetimes representing each hour from start to end.

    Args:
        start: The start of the range (inclusive).
        end: The end of the range.
        include_end: Whether to include the end time in the result.

    Returns:
        A list of datetimes, each representing the start of an hour.
    """
    result = [
        start + datetime.timedelta(hours=hours)
        for hours in range(int((end - start).total_seconds() // 3600))
    ]
    if include_end:
        result += [end]
    return result


def get_week_based_range(start: datetime.date, end: datetime.date) -> list[datetime.date]:
    """
    Returns a list of dates representing each week (Monday) from start to end.

    Args:
        start: The start date of the range (inclusive, should be a Monday).
        end: The end date of the range (inclusive, should be a Monday).

    Returns:
        A list of dates, each representing the Monday of a week.
    """
    return [
        start + datetime.timedelta(weeks=weeks)
        for weeks in range(int((end - start).total_seconds() // SECONDS_IN_WEEK))
    ] + [end]
