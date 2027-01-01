import typing
from abc import ABC
from builtins import bool
from datetime import datetime, timedelta

from conflowgen.api.truck_arrival_distribution_manager import (
    TruckArrivalDistributionManager,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import ContainersTransportedByTruck
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.previews.inbound_and_outbound_vehicle_capacity_preview import (
    InboundAndOutboundVehicleCapacityPreview,
)


class NumberTrucksPerWeek(typing.NamedTuple):
    #: The number of containers moved on the inbound journey
    inbound: float

    #: The number of containers moved on the outbound journey
    outbound: float


class TruckGateThroughputPreview(AbstractPreviewWithTransportationBuffer, ABC):
    """
    This preview estimates truck traffic for every hour in the complete scenario period.

    The preview returns a data structure that can be used for generating reports (e.g., in text or as a figure). The
    preview is intended to provide an estimate of the truck gate throughput for the given inputs. It does not
    consider all factors that may impact the actual truck gate throughput.
    """

    def __init__(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        transportation_buffer: float,
    ):
        super().__init__(start_date, end_date, transportation_buffer)
        self.inbound_and_outbound_vehicle_capacity_preview = (
            InboundAndOutboundVehicleCapacityPreview(
                self.start_date,
                self.end_date,
                self.transportation_buffer,
            )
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
        self.inbound_and_outbound_vehicle_capacity_preview.hypothesize_with_mode_of_transport_distribution(
            mode_of_transport_distribution
        )
        DataSummariesCache.reset_cache()

    @DataSummariesCache.cache_result
    def _get_total_trucks(self) -> ContainersTransportedByTruck:
        # Calculate the truck capacity for export containers using the inbound container capacities
        inbound_used_and_maximum_capacity = self.inbound_and_outbound_vehicle_capacity_preview.get_inbound_capacity_of_vehicles()
        outbound_used_and_maximum_capacity = self.inbound_and_outbound_vehicle_capacity_preview.get_outbound_capacity_of_vehicles()

        # Get the total truck capacity in TEU
        inbound_containers_transported_by_truck = (
            inbound_used_and_maximum_capacity.containers[ModeOfTransport.truck]
        )
        outbound_containers_transported_by_truck = (
            outbound_used_and_maximum_capacity.used.containers[ModeOfTransport.truck]
        )

        total_containers_transported_by_truck = ContainersTransportedByTruck(
            inbound=inbound_containers_transported_by_truck,
            outbound=outbound_containers_transported_by_truck,
        )

        return total_containers_transported_by_truck

    @DataSummariesCache.cache_result
    def _get_number_of_trucks_per_week(self) -> NumberTrucksPerWeek:
        # Calculate average number of trucks per week
        num_weeks = (self.end_date - self.start_date).days / 7
        total_trucks = self._get_total_trucks()
        inbound_trucks_per_week = total_trucks.inbound / num_weeks
        outbound_trucks_per_week = total_trucks.outbound / num_weeks

        total_weekly_trucks = NumberTrucksPerWeek(
            inbound=inbound_trucks_per_week, outbound=outbound_trucks_per_week
        )

        return total_weekly_trucks

    @DataSummariesCache.cache_result
    def get_truck_arrivals_over_time(
        self, inbound: bool = True, outbound: bool = True,
        start_time: datetime | None = None, end_time: datetime | None = None,
    ) -> dict[datetime, float]:
        """
        Estimate truck arrivals for every hour in the complete scenario horizon.

        The weekly arrival distribution is repeated over the scenario horizon.
        Values are expected truck counts and can therefore be fractional.

        Args:
            inbound: Include trucks delivering containers.
            outbound: Include trucks picking up containers.
            start_time: First hour to estimate, defaulting to the scenario start.
            end_time: Last hour to estimate, defaulting to the scenario end.
        """
        if not inbound and not outbound:
            raise ValueError("At least one of inbound or outbound must be True.")

        distribution = TruckArrivalDistributionManager().get_truck_arrival_distribution()
        weekly_trucks = self._get_number_of_trucks_per_week()
        selected_weekly_trucks = (
            (weekly_trucks.inbound if inbound else 0.0)
            + (weekly_trucks.outbound if outbound else 0.0)
        )

        start = start_time or datetime.combine(self.start_date, datetime.min.time())
        end = end_time or datetime.combine(
            self.end_date, datetime.max.time()
        )
        if start > end:
            raise ValueError("The start time must not be after the end time.")
        start = start.replace(minute=0, second=0, microsecond=0)
        end = end.replace(minute=0, second=0, microsecond=0)
        result: dict[datetime, float] = {}
        current = start
        while current <= end:
            hour_of_week = current.weekday() * 24 + current.hour
            result[current] = selected_weekly_trucks * distribution.get(
                hour_of_week, 0.0
            )
            current += timedelta(hours=1)
        return result

    @DataSummariesCache.cache_result
    def get_weekly_truck_arrivals(
        self, inbound: bool = True, outbound: bool = True
    ) -> dict[int, int]:

        assert inbound or outbound, "At least one of inbound or outbound must be True"

        # Get truck arrival distribution
        truck_arrival_probability_distribution = (
            TruckArrivalDistributionManager().get_truck_arrival_distribution()
        )

        truck_arrival_integer_distribution = {}
        weekly_trucks = self._get_number_of_trucks_per_week()
        for time, probability in truck_arrival_probability_distribution.items():
            truck_arrival_integer_distribution[time] = 0
            if inbound:
                truck_arrival_integer_distribution[time] += round(probability * weekly_trucks.inbound)
            if outbound:
                truck_arrival_integer_distribution[time] += round(probability * weekly_trucks.outbound)

        return truck_arrival_integer_distribution
