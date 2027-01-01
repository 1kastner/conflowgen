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

        The quayside and gates count inbound and outbound movements. The yard counts
        each container once by flow direction. The totals and corresponding TEU
        are scaled based on the scenario duration to give per-period rates.

        Args:
            period: The target period for scaling: "day" (default), "week", "month", or "year".
            start_date: Only include containers that arrive after the given start time.
            end_date: Only include containers that depart before the given end time.

        Returns:
            A TerminalThroughputAnalysisResult with throughput values for each area,
            expressed in both containers and TEU per period.
        """
        scaling.validate_period(period)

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

        inbound_values: dict[ModeOfTransport, tuple[int, float]] = {
            mode: (0, 0.0) for mode in ModeOfTransport
        }
        outbound_values = inbound_values.copy()
        yard_values: dict[FlowDirection, tuple[int, float]] = {
            flow_direction: (0, 0.0) for flow_direction in FlowDirection
        }
        for container in Container.select().iterator():
            arrival = container.get_arrival_time()
            departure = container.get_departure_time()
            if arrival < effective_start_date or departure > effective_end_date:
                continue

            teu = container.occupied_teu
            count, total_teu = inbound_values[container.delivered_by]
            inbound_values[container.delivered_by] = (count + 1, total_teu + teu)
            count, total_teu = outbound_values[container.picked_up_by]
            outbound_values[container.picked_up_by] = (count + 1, total_teu + teu)
            count, total_teu = yard_values[container.flow_direction]
            yard_values[container.flow_direction] = (count + 1, total_teu + teu)

        def _vehicle_throughput(modes: set[ModeOfTransport]) -> DirectionalThroughput:
            return _directional_throughput(
                sum(inbound_values[mode][0] for mode in modes),
                sum(inbound_values[mode][1] for mode in modes),
                sum(outbound_values[mode][0] for mode in modes),
                sum(outbound_values[mode][1] for mode in modes),
            )

        quayside = _vehicle_throughput(cls.QUAY_SIDE_VEHICLES)
        truck_gate = _vehicle_throughput({ModeOfTransport.truck})
        rail_gate = _vehicle_throughput({ModeOfTransport.train})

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
