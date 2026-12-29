from __future__ import annotations

import logging
import math
from typing import Any

logger = logging.getLogger("conflowgen")


def ensure_all_frequencies_sum_up_to_one(
    distribution: dict[Any, float], context: Any | None = None
) -> dict[Any, float]:
    keys, fractions = zip(*distribution.items())

    try:
        sum_of_fractions = sum(fractions)
    except TypeError as error:
        raise ValueError("All values in the distribution must be numeric.") from error

    if not math.isclose(sum_of_fractions, 1):
        context_text = f"for '{context}' " if context else ""
        logger.debug(
            "Sum of fractions was not 1 %sand was automatically normalized.",
            context_text,
        )
        fractions = [fraction / sum_of_fractions for fraction in fractions]
        for fraction in fractions:
            assert fraction >= 0
    normalized_distribution = dict(zip(keys, fractions))
    return normalized_distribution


def normalize_distribution_with_no_dependent_variable(
    distribution: dict[Any, float],
    values_are_frequencies: bool,
    context: Any | None = None,
) -> dict[Any, Any]:
    if values_are_frequencies:
        return ensure_all_frequencies_sum_up_to_one(distribution, context)
    return distribution


def normalize_distribution_with_one_dependent_variable(
    distributions: dict[Any, dict[Any, float]],
    values_are_frequencies: bool,
    context: Any | None = None,
) -> dict[Any, dict[Any, float]]:
    normalized_distributions = {}
    for first_level_key, second_level_distribution in distributions.items():
        adapted_context = str(first_level_key)
        if context:
            adapted_context = f"{context} : " + adapted_context
        normalized_second_level_distribution = (
            normalize_distribution_with_no_dependent_variable(
                second_level_distribution,
                values_are_frequencies=values_are_frequencies,
                context=adapted_context,
            )
        )
        normalized_distributions[first_level_key] = normalized_second_level_distribution
    return normalized_distributions


def normalize_distribution_with_two_dependent_variables(
    distributions: dict[Any, dict[Any, dict[Any, float]]], values_are_frequencies: bool
) -> dict[Any, dict[Any, dict[Any, float]]]:
    normalized_distributions = {}
    for first_level_key, second_level_distribution in distributions.items():
        normalized_second_level_distribution = (
            normalize_distribution_with_one_dependent_variable(
                second_level_distribution,
                context=first_level_key,
                values_are_frequencies=values_are_frequencies,
            )
        )
        normalized_distributions[first_level_key] = normalized_second_level_distribution
    return normalized_distributions
