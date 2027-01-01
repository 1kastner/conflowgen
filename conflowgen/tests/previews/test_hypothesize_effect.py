import datetime
import unittest

from conflowgen.api.container_length_distribution_manager import (
    ContainerLengthDistributionManager,
)
from conflowgen.api.truck_arrival_distribution_manager import (
    TruckArrivalDistributionManager,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.container_flow_by_vehicle_type_preview import (
    ContainerFlowByVehicleTypePreview,
)
from conflowgen.previews.inbound_and_outbound_vehicle_capacity_preview import (
    InboundAndOutboundVehicleCapacityPreview,
)
from conflowgen.previews.terminal_throughput_preview import TerminalThroughputPreview
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db

START_DATE = datetime.date(2025, 2, 3)
END_DATE = datetime.date(2025, 2, 17)
TRANSPORTATION_BUFFER = 0.2


def _make_distribution(
    truck: float,
    train: float,
    barge: float,
    feeder: float,
    deep_sea_vessel: float,
) -> dict[ModeOfTransport, dict[ModeOfTransport, float]]:
    """Create a mode of transport distribution with the given outbound shares for every inbound vehicle type."""
    return {
        inbound_vehicle_type: {
            ModeOfTransport.truck: truck,
            ModeOfTransport.train: train,
            ModeOfTransport.barge: barge,
            ModeOfTransport.feeder: feeder,
            ModeOfTransport.deep_sea_vessel: deep_sea_vessel,
        }
        for inbound_vehicle_type in ModeOfTransport
    }


#: The distribution stored in the database during setUp.
STORED_DISTRIBUTION = _make_distribution(0.2, 0.3, 0.0, 0.3, 0.2)
#: Hypothesized distribution routing everything to trucks.
ALL_TO_TRUCK_DISTRIBUTION = _make_distribution(1.0, 0.0, 0.0, 0.0, 0.0)


class TestHypothesizeEffect(unittest.TestCase):
    """Regression tests that hypothesize_with_mode_of_transport_distribution affects preview results.

    The hypothesized distribution must be used not only by ContainerFlowByVehicleTypePreview but also by the
    capacity-based previews, which derive the truck capacities from the distribution via
    InboundAndOutboundVehicleCapacityCalculatorService.
    """

    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                ModeOfTransportDistribution,
                ContainerLengthDistribution,
                TruckArrivalDistribution,
                ContainerFlowGenerationProperties,
            ]
        )
        ModeOfTransportDistributionRepository().set_mode_of_transport_distributions(
            STORED_DISTRIBUTION
        )
        ContainerLengthDistributionManager().set_container_length_distribution(
            {
                ContainerLength.other: 0.001,
                ContainerLength.twenty_feet: 0.4,
                ContainerLength.forty_feet: 0.57,
                ContainerLength.forty_five_feet: 0.029,
            }
        )
        TruckArrivalDistributionManager().set_truck_arrival_distribution({3: 0.2, 4: 0.8})
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2025, 2, 3),
            end_date=datetime.datetime(2025, 2, 17),
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 2, 5),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=-1,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=datetime.date(2025, 2, 6),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=100,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

    def _assert_hypothesize_changes_result(self, preview, query_method):
        """Assert that hypothesize_with_mode_of_transport_distribution changes the query result."""
        before = query_method()
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_TRUCK_DISTRIBUTION)
        DataSummariesCache.reset_cache()
        after = query_method()
        self.assertNotEqual(
            before,
            after,
            "hypothesize_with_mode_of_transport_distribution had no effect on the query result",
        )

    def test_capacity_preview_hypothesize_changes_outbound_capacity(self):
        """The truck row of the outbound capacity must respond to the hypothesized distribution."""
        preview = InboundAndOutboundVehicleCapacityPreview(
            START_DATE, END_DATE, TRANSPORTATION_BUFFER
        )
        self._assert_hypothesize_changes_result(
            preview, preview.get_outbound_capacity_of_vehicles
        )

    def test_truck_gate_preview_hypothesize_changes_weekly_arrivals(self):
        """Truck gate arrivals must respond to the hypothesized distribution."""
        preview = TruckGateThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_changes_result(
            preview, lambda: preview.get_weekly_truck_arrivals(True, True)
        )

    def test_terminal_preview_hypothesize_changes_comparison(self):
        """The terminal throughput comparison must respond to the hypothesized distribution."""
        preview = TerminalThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_changes_result(
            preview, preview.get_throughput_comparison
        )

    def test_container_flow_preview_hypothesize_changes_truck_inbound_flow(self):
        """Hypothesize must reach the nested capacity preview, changing the truck inbound flow row."""
        preview = ContainerFlowByVehicleTypePreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        before = preview.get_inbound_to_outbound_flow()
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_TRUCK_DISTRIBUTION)
        DataSummariesCache.reset_cache()
        after = preview.get_inbound_to_outbound_flow()
        # Each flow row sums to the inbound TEU of the respective vehicle type (distribution rows sum to one).
        self.assertNotEqual(
            sum(before[ModeOfTransport.truck].values()),
            sum(after[ModeOfTransport.truck].values()),
            "The hypothesized distribution did not reach the nested capacity preview",
        )


if __name__ == "__main__":
    unittest.main()
