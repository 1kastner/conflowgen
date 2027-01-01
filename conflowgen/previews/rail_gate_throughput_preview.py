from __future__ import annotations

import datetime
import typing

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_validators import (
    validate_distribution_with_one_dependent_variable,
)
from conflowgen.domain_models.factories.fleet_factory import (
    create_arrivals_within_time_range,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.abstract_preview import AbstractPreviewWithTransportationBuffer
from conflowgen.previews.inbound_and_outbound_vehicle_capacity_preview import (
    InboundAndOutboundVehicleCapacityPreview,
)


class TeuPerDay(typing.NamedTuple):
    #: The TEU arriving by train
    inbound: float

    #: The TEU departing by train
    outbound: float


class RailGateThroughputPreview(AbstractPreviewWithTransportationBuffer):
    """
    This preview estimates the average number of TEU that arrive and depart by train every 24 hours.
    It is based on the schedules and the input distributions and does not consider all factors that may impact the
    actual rail gate throughput.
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
        mode_of_transport_distribution: dict[ModeOfTransport, dict[ModeOfTransport, float]],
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
    def get_daily_teu(self) -> TeuPerDay:
        """
        Returns:
            The average TEU per 24 hours for containers arriving and departing by train.
        """
        capacity_preview = self.inbound_and_outbound_vehicle_capacity_preview
        inbound_teu = capacity_preview.get_inbound_capacity_of_vehicles().teu[ModeOfTransport.train]
        outbound_teu = capacity_preview.get_outbound_capacity_of_vehicles().used.teu[ModeOfTransport.train]
        num_days = (self.end_date - self.start_date).days
        assert num_days > 0, "The scenario must span at least one day"
        return TeuPerDay(inbound=inbound_teu / num_days, outbound=outbound_teu / num_days)

    @DataSummariesCache.cache_result
    def get_daily_teu_over_time(self) -> dict[datetime.date, TeuPerDay]:
        """
        Returns:
            The TEU arriving and departing by train for each day, keyed by date.
            Based on the train schedules and assumes balanced container flows.
            Returns an empty dict if no train schedules exist.
        """
        train_schedules = list(Schedule.select().where(Schedule.vehicle_type == ModeOfTransport.train))
        if not train_schedules:
            return {}

        inbound_daily: dict[datetime.date, float] = {}
        outbound_daily: dict[datetime.date, float] = {}

        current_date = self.start_date
        while current_date <= self.end_date:
            inbound_daily[current_date] = 0.0
            outbound_daily[current_date] = 0.0
            current_date += datetime.timedelta(days=1)

        schedule: Schedule
        for schedule in train_schedules:
            arrivals = create_arrivals_within_time_range(
                self.start_date,
                schedule.vehicle_arrives_at,
                self.end_date,
                schedule.vehicle_arrives_every_k_days,
                schedule.vehicle_arrives_at_time,
            )
            for arrival in arrivals:
                arrival_date = arrival.date()
                inbound_daily[arrival_date] += schedule.average_inbound_container_volume
                outbound_daily[arrival_date] += schedule.average_inbound_container_volume

        return {
            date: TeuPerDay(inbound=inbound_teu, outbound=outbound_daily[date])
            for date, inbound_teu in inbound_daily.items()
        }
