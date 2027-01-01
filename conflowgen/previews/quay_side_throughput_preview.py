from abc import ABC
from datetime import datetime
from typing import ClassVar

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    ContainerVolume,
    InboundAndOutboundContainerVolume,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.previews.container_flow_by_vehicle_type_preview import (
    ContainerFlowByVehicleTypePreview,
)
from conflowgen.tools.scaling import validate_period
from conflowgen.tools.time_windows import (
    DAY_WEEK_MONTH_PERIODS,
    get_next_period,
    get_period_start,
    get_previous_period,
)


class QuaySideThroughputPreview(AbstractPreviewWithTransportationBuffer, ABC):
    """
    This preview calculates the quayside throughput based on the schedules.

    The preview returns a data structure that can be used for generating reports (e.g., in text or as a figure). The
    preview is intended to provide an estimate of the quayside throughput for the given inputs.
    """

    QUAY_SIDE_VEHICLES: ClassVar[set[ModeOfTransport]] = {
        ModeOfTransport.deep_sea_vessel,
        ModeOfTransport.feeder,
        # barges are counted as hinterland here
    }

    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
    ):
        super().__init__(start_date, end_date, transportation_buffer)
        self.container_flow_by_vehicle_type = ContainerFlowByVehicleTypePreview(
            self.start_date,
            self.end_date,
            self.transportation_buffer,
        )

    def hypothesize_with_mode_of_transport_distribution(
        self,
        mode_of_transport_distribution: dict[
            ModeOfTransport, dict[ModeOfTransport, float]
        ],
    ):
        validate_distribution_with_one_dependent_variable(
            mode_of_transport_distribution,
            ModeOfTransport,
            ModeOfTransport,
            values_are_frequencies=True,
        )
        self.container_flow_by_vehicle_type.hypothesize_with_mode_of_transport_distribution(
            mode_of_transport_distribution
        )
        DataSummariesCache.reset_cache()

    @DataSummariesCache.cache_result
    def get_quay_side_throughput(self) -> InboundAndOutboundContainerVolume:
        inbound_to_outbound_flow = (
            self.container_flow_by_vehicle_type.get_inbound_to_outbound_flow()
        )

        quayside_inbound_container_volume_in_teu: int = 0
        quayside_outbound_container_volume_in_teu: int = 0

        inbound_vehicle_type: ModeOfTransport
        outbound_vehicle_type: ModeOfTransport
        for inbound_vehicle_type, to_outbound_flow in inbound_to_outbound_flow.items():
            for outbound_vehicle_type, container_volume in to_outbound_flow.items():
                if inbound_vehicle_type in self.QUAY_SIDE_VEHICLES:
                    quayside_inbound_container_volume_in_teu += container_volume
                if outbound_vehicle_type in self.QUAY_SIDE_VEHICLES:
                    quayside_outbound_container_volume_in_teu += container_volume

        teu_factor = ContainerLengthDistributionRepository().get_teu_factor()

        epsilon = 0.1

        result = InboundAndOutboundContainerVolume(
            inbound=ContainerVolume(
                teu=quayside_inbound_container_volume_in_teu,
                containers=int(
                    (quayside_inbound_container_volume_in_teu + epsilon) / teu_factor
                ),
            ),
            outbound=ContainerVolume(
                teu=quayside_outbound_container_volume_in_teu,
                containers=int(
                    (quayside_outbound_container_volume_in_teu + epsilon) / teu_factor
                ),
            ),
        )

        return result

    def get_throughput_over_time(
        self, period: str = "day", direction: str = "both"
    ) -> dict[datetime, float]:
        """
        Estimate quay-side container movements for each time period.

        Truck-delivered exports are assigned to the arrival period of the scheduled
        vehicle whose truck-bound imports imply those exports.

        Args:
            period: The time period for aggregation: "day" (default), "week", or "month".
            direction: "inbound" for discharged, "outbound" for loaded, or "both" (default).

        Returns:
            Estimated container movements per period, keyed by period start.
        """
        validate_period(period, DAY_WEEK_MONTH_PERIODS)
        if direction not in ("both", "inbound", "outbound"):
            raise ValueError(f"Invalid direction '{direction}'. Must be 'both', 'inbound', or 'outbound'.")

        assert self.start_date is not None
        assert self.end_date is not None

        teu_factor = ContainerLengthDistributionRepository.get_teu_factor()
        distribution = self.container_flow_by_vehicle_type.mode_of_transport_distribution
        pickup_distribution = ModeOfTransportDistributionRepository().get_distribution()
        truck_to_quay_side_fraction = sum(
            fraction
            for vehicle_type, fraction in distribution[ModeOfTransport.truck].items()
            if vehicle_type in self.QUAY_SIDE_VEHICLES
        )
        movements: dict[datetime, tuple[float, float]] = {}

        for schedule in Schedule.select():
            arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            containers_per_arrival = schedule.average_inbound_container_volume / teu_factor
            inbound_is_quay_side = schedule.vehicle_type in self.QUAY_SIDE_VEHICLES
            outbound_quay_side_fraction = sum(
                fraction
                for vehicle_type, fraction in distribution[schedule.vehicle_type].items()
                if vehicle_type in self.QUAY_SIDE_VEHICLES
            )
            truck_export_fraction = (
                pickup_distribution[schedule.vehicle_type][ModeOfTransport.truck]
                * truck_to_quay_side_fraction
                if schedule.vehicle_type in ModeOfTransport.get_scheduled_vehicles()
                else 0
            )
            for arrival in arrivals:
                period_start = get_period_start(period, arrival)
                discharged, loaded = movements.get(period_start, (0.0, 0.0))
                if inbound_is_quay_side:
                    discharged += containers_per_arrival
                loaded += containers_per_arrival * (
                    outbound_quay_side_fraction + truck_export_fraction
                )
                movements[period_start] = (discharged, loaded)

        if not movements:
            return {}

        first_window = get_period_start(period, min(movements))
        last_window = get_period_start(period, max(movements))
        result: dict[datetime, float] = {}
        window = first_window
        while window <= last_window:
            discharged, loaded = movements.get(window, (0.0, 0.0))
            result[window] = (
                (discharged if direction in ("both", "inbound") else 0)
                + (loaded if direction in ("both", "outbound") else 0)
            )
            window = get_next_period(period, window)
        return result
