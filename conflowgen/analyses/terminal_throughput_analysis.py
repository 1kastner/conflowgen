from __future__ import annotations

import datetime
import typing

from conflowgen.analyses.abstract_analysis import AbstractAnalysis
from conflowgen.application.repositories.container_flow_generation_properties_repository import (
    ContainerFlowGenerationPropertiesRepository,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    TerminalThroughputComparison,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.tools import scaling


class TerminalThroughputAnalysis(AbstractAnalysis):
    """
    This analysis can be run after the synthetic data has been generated.
    It compares the throughput of the four main terminal areas (quayside, yard, truck gate, rail gate)
    and scales the results to daily, weekly, monthly, or annual statistics.
    The results are expressed in both containers (boxes) and TEU.
    """

    QUAY_SIDE_VEHICLES: typing.ClassVar[set[ModeOfTransport]] = {
        ModeOfTransport.deep_sea_vessel,
        ModeOfTransport.feeder,
    }

    @classmethod
    @DataSummariesCache.cache_result
    def get_throughput_comparison(
        cls,
        period: str = "day",
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
    ) -> TerminalThroughputComparison:
        """
        Compare the throughput of the four main terminal areas, scaled to the selected period.

        Each area counts container movements (inbound + outbound) and the corresponding TEU.
        The totals are scaled based on the scenario duration to give per-period rates.

        Args:
            period: The target period for scaling: "day" (default), "week", "month", or "year".
            start_date: Only include containers that arrive after the given start time.
            end_date: Only include containers that depart before the given end time.

        Returns:
            A TerminalThroughputComparison with throughput values for each area,
            expressed in both containers and TEU per period.
        """
        if period not in scaling.VALID_PERIODS:
            raise ValueError(
                f"Invalid period '{period}'. Must be one of {scaling.VALID_PERIODS}."
            )

        if start_date is None or end_date is None:
            properties = ContainerFlowGenerationPropertiesRepository.get_container_flow_generation_properties()
            assert properties.start_date is not None
            assert properties.end_date is not None

            effective_start_date = start_date or datetime.datetime.combine(
                properties.start_date, datetime.time.min
            )
            effective_end_date = end_date or datetime.datetime.combine(
                properties.end_date + datetime.timedelta(days=1), datetime.time.min
            )
        else:
            effective_start_date = start_date
            effective_end_date = end_date

        duration_days = (
            effective_end_date - effective_start_date
        ).total_seconds() / datetime.timedelta(days=1).total_seconds()

        def _is_in_range(container: Container) -> bool:
            arrival = container.get_arrival_time()
            departure = container.get_departure_time()
            if arrival < effective_start_date:
                return False
            if departure > effective_end_date:
                return False
            return True

        all_containers = [c for c in Container.select() if _is_in_range(c)]

        # Quayside: containers delivered by or picked up by quay-side vehicles
        quayside_containers = 0
        quayside_teu = 0.0
        for container in all_containers:
            if container.delivered_by in cls.QUAY_SIDE_VEHICLES:
                quayside_containers += 1
                quayside_teu += container.occupied_teu
            if container.picked_up_by in cls.QUAY_SIDE_VEHICLES:
                quayside_containers += 1
                quayside_teu += container.occupied_teu

        # Yard: all containers enter and leave the yard (2 movements per container)
        yard_containers = 0
        yard_teu = 0.0
        for container in all_containers:
            yard_containers += 2  # entering + leaving
            yard_teu += 2 * container.occupied_teu

        # Truck gate: containers delivered by or picked up by trucks
        truck_gate_containers = 0
        truck_gate_teu = 0.0
        for container in all_containers:
            if container.delivered_by == ModeOfTransport.truck:
                truck_gate_containers += 1
                truck_gate_teu += container.occupied_teu
            if container.picked_up_by == ModeOfTransport.truck:
                truck_gate_containers += 1
                truck_gate_teu += container.occupied_teu

        # Rail gate: containers delivered by or picked up by trains
        rail_gate_containers = 0
        rail_gate_teu = 0.0
        for container in all_containers:
            if container.delivered_by == ModeOfTransport.train:
                rail_gate_containers += 1
                rail_gate_teu += container.occupied_teu
            if container.picked_up_by == ModeOfTransport.train:
                rail_gate_containers += 1
                rail_gate_teu += container.occupied_teu

        # Scale all values to the target period
        quayside = AreaThroughput(
            containers=scaling.scale_value(quayside_containers, duration_days, period),
            teu=scaling.scale_value(quayside_teu, duration_days, period),
        )
        yard = AreaThroughput(
            containers=scaling.scale_value(yard_containers, duration_days, period),
            teu=scaling.scale_value(yard_teu, duration_days, period),
        )
        truck_gate = AreaThroughput(
            containers=scaling.scale_value(truck_gate_containers, duration_days, period),
            teu=scaling.scale_value(truck_gate_teu, duration_days, period),
        )
        rail_gate = AreaThroughput(
            containers=scaling.scale_value(rail_gate_containers, duration_days, period),
            teu=scaling.scale_value(rail_gate_teu, duration_days, period),
        )

        return TerminalThroughputComparison(
            quayside=quayside,
            yard=yard,
            truck_gate=truck_gate,
            rail_gate=rail_gate,
        )
