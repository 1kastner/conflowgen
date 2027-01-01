"""
Utility functions for scaling total values to per-period rates.

This module provides functions to convert aggregate totals (e.g., total container
movements over a scenario duration) into daily, weekly, monthly, or annual rates.
"""

from __future__ import annotations

import datetime

#: Average number of days per month (365.25 / 12)
AVERAGE_DAYS_PER_MONTH = 30.4375

#: Number of days in a week
DAYS_PER_WEEK = 7

#: Number of days in a year
DAYS_PER_YEAR = 365

VALID_PERIODS = ("day", "week", "month", "year")


def validate_throughput_unit(unit: str) -> None:
    """Raise ValueError if the throughput unit is not supported."""
    if unit not in ("containers", "teu"):
        raise ValueError(f"Invalid unit '{unit}'. Must be 'containers' or 'teu'.")


def validate_period(period: str, valid_periods: tuple[str, ...] = VALID_PERIODS) -> None:
    """Raise ValueError if the period is not among the valid periods."""
    if period not in valid_periods:
        raise ValueError(
            f"Invalid period '{period}'. Must be one of {valid_periods}."
        )


def get_scenario_duration_days(
    start_date: datetime.date, end_date: datetime.date
) -> int:
    """
    Calculate the number of days between two dates.

    Args:
        start_date: The start date of the scenario.
        end_date: The end date of the scenario.

    Returns:
        The number of days in the scenario duration.
    """
    return (end_date - start_date).days


def get_period_divisor(period: str, duration_days: int) -> float:
    """
    Get the divisor to convert a total value to a per-period rate.

    Args:
        period: The target period: "day", "week", "month", or "year".
        duration_days: The total duration in days.

    Returns:
        The divisor to apply to a total value (i.e., number of periods in the duration).

    Raises:
        ValueError: If the period is invalid or duration is non-positive.
    """
    if duration_days <= 0:
        raise ValueError(f"Duration must be positive, got {duration_days} days")
    validate_period(period)

    if period == "day":
        return float(duration_days)
    if period == "week":
        return duration_days / DAYS_PER_WEEK
    if period == "month":
        return duration_days / AVERAGE_DAYS_PER_MONTH
    # year
    return duration_days / DAYS_PER_YEAR


def scale_value(value: float, duration_days: int, target_period: str) -> float:
    """
    Scale a total value to a per-period rate.

    Args:
        value: The total value over the scenario duration.
        duration_days: The total duration in days.
        target_period: The target period: "day", "week", "month", or "year".

    Returns:
        The scaled value per target period.
    """
    divisor = get_period_divisor(target_period, duration_days)
    return value / divisor


def get_period_label(period: str) -> str:
    """
    Get the human-readable label for a period.

    Args:
        period: The period: "day", "week", "month", or "year".

    Returns:
        The label: "daily", "weekly", "monthly", or "annual".

    Raises:
        ValueError: If the period is invalid.
    """
    labels = {
        "day": "daily",
        "week": "weekly",
        "month": "monthly",
        "year": "annual",
    }
    validate_period(period)
    return labels[period]


def get_period_unit_label(period: str) -> str:
    """
    Get the unit label for a period (e.g., for axis labels).

    Args:
        period: The period: "day", "week", "month", or "year".

    Returns:
        The unit label: "(daily)", "(weekly)", "(monthly)", or "(annual)".

    Raises:
        ValueError: If the period is invalid.
    """
    labels = {
        "day": "(daily)",
        "week": "(weekly)",
        "month": "(monthly)",
        "year": "(annual)",
    }
    validate_period(period)
    return labels[period]
