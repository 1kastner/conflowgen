from __future__ import annotations

import datetime
import typing

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    ContainerVolumeByVehicleType,
    OutboundUsedAndMaximumCapacity,
    TerminalThroughputComparison,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.previews.inbound_and_outbound_vehicle_capacity_preview import (
    InboundAndOutboundVehicleCapacityPreview,
)
from conflowgen.tools import scaling


class TerminalThroughputPreview(AbstractPreviewWithTransportationBuffer):
    """
    This preview estimates the throughput of the four main terminal areas (quayside, yard, truck gate, rail gate)
    before the synthetic data has been generated.
    The estimates are scaled to daily, weekly, monthly, or annual statistics and expressed in both containers and TEU.
    """

    QUAY_SIDE_VEHICLES: typing.ClassVar[set[ModeOfTransport]] = {
        ModeOfTransport.deep_sea_vessel,
        ModeOfTransport.feeder,
    }

    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
    ):
        super().__init__(start_date, end_date, transportation_buffer)
        self.capacity_preview = InboundAndOutboundVehicleCapacityPreview(
            self.start_date,
            self.end_date,
            self.transportation_buffer,
        )

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ],
    ) -> None:
        validate_distribution_with_one_dependent_variable(
            mode_of_transport_distribution,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        self.capacity_preview.hypothesize_with_mode_of_transport_distribution(
            mode_of_transport_distribution
        )
        DataSummariesCache.reset_cache()

    @staticmethod
    def _get_inbound_and_outbound_for_vehicle_type(
        vehicle_types: set[ModeOfTransport],
        inbound: ContainerVolumeByVehicleType,
        outbound: OutboundUsedAndMaximumCapacity,
    ) -> tuple[float, float]:
        """Get total container count and TEU for the given vehicle types (inbound + outbound)."""
        assert inbound.containers is not None
        assert outbound.used.containers is not None
        inbound_containers = sum(inbound.containers[vt] for vt in vehicle_types if vt in inbound.containers)
        inbound_teu = sum(inbound.teu[vt] for vt in vehicle_types if vt in inbound.teu)
        outbound_containers = sum(outbound.used.containers[vt] for vt in vehicle_types if vt in outbound.used.containers)
        outbound_teu = sum(
            outbound.used.teu[vt] for vt in vehicle_types if vt in outbound.used.teu
        )
        total_containers = inbound_containers + outbound_containers
        total_teu = inbound_teu + outbound_teu
        return total_containers, total_teu

    @DataSummariesCache.cache_result
    def get_throughput_comparison(
        self,
        period: str = "day",
    ) -> TerminalThroughputComparison:
        """
        Estimate the throughput of the four main terminal areas, scaled to the selected period.

        The estimates are based on the scheduled vehicle capacities and input distributions.
        The quayside and gates count inbound and outbound movements; the yard counts each
        inbound container once. Both containers and the corresponding TEU are reported.

        Args:
            period: The target period for scaling: "day" (default), "week", "month", or "year".

        Returns:
            A TerminalThroughputComparison with estimated throughput for each area,
            expressed in both containers and TEU per period.
        """
        scaling.validate_period(period)

        assert self.start_date is not None
        assert self.end_date is not None
        duration_days = scaling.get_scenario_duration_days(
            self.start_date, self.end_date
        )
        inbound = self.capacity_preview.get_inbound_capacity_of_vehicles()
        outbound = self.capacity_preview.get_outbound_capacity_of_vehicles()

        # Quayside: deep-sea vessels and feeders
        quayside_containers, quayside_teu = self._get_inbound_and_outbound_for_vehicle_type(
            self.QUAY_SIDE_VEHICLES, inbound, outbound
        )

        # Rail gate: trains
        rail_gate_containers, rail_gate_teu = self._get_inbound_and_outbound_for_vehicle_type(
            {ModeOfTransport.train}, inbound, outbound
        )

        # Truck gate: trucks
        truck_gate_containers, truck_gate_teu = self._get_inbound_and_outbound_for_vehicle_type(
            {ModeOfTransport.truck}, inbound, outbound
        )

        yard_teu = sum(inbound.teu.values())
        assert inbound.containers is not None
        yard_containers = sum(inbound.containers.values())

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
