from __future__ import annotations

import datetime
import typing

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    TerminalThroughputComparison,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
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

    @DataSummariesCache.cache_result
    def get_throughput_comparison(
        self,
        period: str = "day",
    ) -> TerminalThroughputComparison:
        """
        Estimate the throughput of the four main terminal areas, scaled to the selected period.

        The estimates are based on the scheduled vehicle capacities and input distributions.
        Each area counts container movements (inbound + outbound) and the corresponding TEU.

        Args:
            period: The target period for scaling: "day" (default), "week", "month", or "year".

        Returns:
            A TerminalThroughputComparison with estimated throughput for each area,
            expressed in both containers and TEU per period.
        """
        if period not in scaling.VALID_PERIODS:
            raise ValueError(
                f"Invalid period '{period}'. Must be one of {scaling.VALID_PERIODS}."
            )

        assert self.start_date is not None
        assert self.end_date is not None
        duration_days = scaling.get_scenario_duration_days(
            self.start_date, self.end_date
        )

        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()

        inbound = self.capacity_preview.get_inbound_capacity_of_vehicles()
        outbound = self.capacity_preview.get_outbound_capacity_of_vehicles()

        def _get_volume(
            vehicle_types: set[ModeOfTransport],
        ) -> tuple[float, float]:
            """Get total TEU and container count for the given vehicle types (inbound + outbound)."""
            inbound_teu = sum(inbound.teu[vt] for vt in vehicle_types if vt in inbound.teu)
            outbound_teu = sum(
                outbound.used.teu[vt] for vt in vehicle_types if vt in outbound.used.teu
            )
            total_teu = inbound_teu + outbound_teu
            total_containers = total_teu / teu_factor if teu_factor > 0 else 0.0
            return total_containers, total_teu

        # Quayside: deep-sea vessels and feeders
        quayside_containers, quayside_teu = _get_volume(self.QUAY_SIDE_VEHICLES)

        # Rail gate: trains
        rail_gate_containers, rail_gate_teu = _get_volume({ModeOfTransport.train})

        # Truck gate: trucks
        truck_gate_containers, truck_gate_teu = _get_volume({ModeOfTransport.truck})

        # Yard: all containers enter and leave the yard (2 movements per container)
        # Estimate based on total inbound volume of all scheduled vehicles
        all_scheduled = {
            ModeOfTransport.deep_sea_vessel,
            ModeOfTransport.feeder,
            ModeOfTransport.barge,
            ModeOfTransport.train,
        }
        total_inbound_teu = sum(
            inbound.teu[vt] for vt in all_scheduled if vt in inbound.teu
        )
        # Each container enters and leaves the yard: 2 movements
        yard_teu = 2 * total_inbound_teu
        yard_containers = yard_teu / teu_factor if teu_factor > 0 else 0.0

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
