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
    DirectionalThroughput,
    FlowDirection,
    TerminalThroughputAnalysisResult,
    YardThroughputByFlowDirection,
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
    ) -> TerminalThroughputAnalysisResult:
        """
        Compare the throughput of the four main terminal areas, scaled to the selected period.

        Each area counts container movements (inbound + outbound) and the corresponding TEU.
        The totals are scaled based on the scenario duration to give per-period rates.

        Args:
            period: The target period for scaling: "day" (default), "week", "month", or "year".
            start_date: Only include containers that arrive after the given start time.
            end_date: Only include containers that depart before the given end time.

        Returns:
            A TerminalThroughputAnalysisResult with throughput values for each area,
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

        def _area_throughput(containers: int, teu: float) -> AreaThroughput:
            return AreaThroughput(
                containers=scaling.scale_value(containers, duration_days, period),
                teu=scaling.scale_value(teu, duration_days, period),
            )

        def _directional_throughput(
            inbound_containers: int,
            inbound_teu: float,
            outbound_containers: int,
            outbound_teu: float,
        ) -> DirectionalThroughput:
            return DirectionalThroughput(
                inbound=_area_throughput(inbound_containers, inbound_teu),
                outbound=_area_throughput(outbound_containers, outbound_teu),
            )

        def _vehicle_throughput(predicate) -> DirectionalThroughput:
            inbound_count = outbound_count = 0
            inbound_teu = outbound_teu = 0.0
            for container in all_containers:
                if predicate(container.delivered_by):
                    inbound_count += 1
                    inbound_teu += container.occupied_teu
                if predicate(container.picked_up_by):
                    outbound_count += 1
                    outbound_teu += container.occupied_teu
            return _directional_throughput(
                inbound_count, inbound_teu, outbound_count, outbound_teu
            )

        quayside = _vehicle_throughput(lambda mode: mode in cls.QUAY_SIDE_VEHICLES)
        truck_gate = _vehicle_throughput(lambda mode: mode == ModeOfTransport.truck)
        rail_gate = _vehicle_throughput(lambda mode: mode == ModeOfTransport.train)

        yard_values: dict[FlowDirection, tuple[int, float]] = {
            flow_direction: (0, 0.0) for flow_direction in FlowDirection
        }
        for container in all_containers:
            count, teu = yard_values[container.flow_direction]
            yard_values[container.flow_direction] = (
                count + 2,
                teu + 2 * container.occupied_teu,
            )

        yard = YardThroughputByFlowDirection(
            import_flow=_area_throughput(*yard_values[FlowDirection.import_flow]),
            export_flow=_area_throughput(*yard_values[FlowDirection.export_flow]),
            transshipment_flow=_area_throughput(*yard_values[FlowDirection.transshipment_flow]),
            undefined=_area_throughput(*yard_values[FlowDirection.undefined]),
        )

        return TerminalThroughputAnalysisResult(
            quayside=quayside,
            yard=yard,
            truck_gate=truck_gate,
            rail_gate=rail_gate,
        )
