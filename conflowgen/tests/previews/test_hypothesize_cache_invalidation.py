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
from conflowgen.previews.modal_split_preview import ModalSplitPreview
from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview
from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview
from conflowgen.previews.truck_gate_throughput_preview import TruckGateThroughputPreview
from conflowgen.previews.vehicle_capacity_exceeded_preview import (
    VehicleCapacityExceededPreview,
)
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
#: Hypothesized distribution routing everything to feeders.
ALL_TO_FEEDER_DISTRIBUTION = _make_distribution(0.0, 0.0, 0.0, 1.0, 0.0)


class TestHypothesizeCacheInvalidation(unittest.TestCase):
    """Regression tests for cache invalidation around hypothesize_with_mode_of_transport_distribution.

    The cache key of :class:`DataSummariesCache` only covers the top-level attributes of the first positional
    argument. Nested preview objects therefore appear only via their identity-based repr, so mutations of nested
    preview state are invisible to the cache. In addition, mutating methods must never themselves be cached,
    otherwise repeated calls can be served from the cache without applying the mutation.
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

    def _assert_query_refreshed_after_hypothesize(self, hypothesize_target, query_method):
        """Assert that a cached query reflects the hypothesized distribution, not a stale cached result."""
        before = query_method()
        hypothesize_target.hypothesize_with_mode_of_transport_distribution(
            ALL_TO_TRUCK_DISTRIBUTION
        )
        after = query_method()
        DataSummariesCache.reset_cache()
        fresh = query_method()
        self.assertNotEqual(
            before,
            fresh,
            "Test setup error: the hypothesized distribution must change the query result",
        )
        self.assertEqual(
            after,
            fresh,
            "Stale cached result returned after hypothesize_with_mode_of_transport_distribution",
        )

    def _assert_hypothesize_sequence_applied(self, preview, nested_previews):
        """Assert that a repeated hypothesize call sequence is always applied, never served from the cache."""
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_FEEDER_DISTRIBUTION)
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_TRUCK_DISTRIBUTION)
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_FEEDER_DISTRIBUTION)
        for nested_preview in nested_previews:
            self.assertEqual(
                nested_preview.mode_of_transport_distribution,
                ALL_TO_FEEDER_DISTRIBUTION,
                "Final hypothesize call was served from the cache and not applied",
            )

    def _assert_hypothesize_applied_after_state_restore(self, preview):
        """Assert that hypothesize is applied even when the instance state returns to a previously cached value."""
        original_distribution = preview.mode_of_transport_distribution
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_FEEDER_DISTRIBUTION)
        # Simulate the instance state returning to a previously cached value.
        preview.mode_of_transport_distribution = original_distribution
        preview.hypothesize_with_mode_of_transport_distribution(ALL_TO_FEEDER_DISTRIBUTION)
        self.assertEqual(
            preview.mode_of_transport_distribution,
            ALL_TO_FEEDER_DISTRIBUTION,
            "Hypothesize call was served from the cache and not applied",
        )

    # --- Delegating previews: queries must reflect the hypothesized distribution ---

    def test_modal_split_preview_hypothesize_refreshes_cached_query(self):
        """A cached query of ModalSplitPreview must not return stale results after hypothesize."""
        preview = ModalSplitPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_query_refreshed_after_hypothesize(
            preview, preview.get_transshipment_and_hinterland_split
        )

    def test_quay_side_throughput_preview_hypothesize_refreshes_cached_query(self):
        """A cached query of QuaySideThroughputPreview must not return stale results after hypothesize."""
        preview = QuaySideThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_query_refreshed_after_hypothesize(
            preview, preview.get_quay_side_throughput
        )

    def test_vehicle_capacity_exceeded_preview_hypothesize_refreshes_cached_query(self):
        """A cached query of VehicleCapacityExceededPreview must not return stale results after hypothesize."""
        preview = VehicleCapacityExceededPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_query_refreshed_after_hypothesize(preview, preview.compare)

    # --- Delegating previews: repeated hypothesize calls must always be applied ---

    def test_modal_split_preview_hypothesize_sequence_is_applied(self):
        """Repeated hypothesize calls on ModalSplitPreview must never be served from the cache."""
        preview = ModalSplitPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_sequence_applied(
            preview, [preview.container_flow_by_vehicle_type_preview]
        )

    def test_quay_side_throughput_preview_hypothesize_sequence_is_applied(self):
        """Repeated hypothesize calls on QuaySideThroughputPreview must never be served from the cache."""
        preview = QuaySideThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_sequence_applied(
            preview, [preview.container_flow_by_vehicle_type]
        )

    def test_rail_gate_throughput_preview_hypothesize_sequence_is_applied(self):
        """Repeated hypothesize calls on RailGateThroughputPreview must never be served from the cache."""
        preview = RailGateThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_sequence_applied(
            preview, [preview.inbound_and_outbound_vehicle_capacity_preview]
        )

    def test_truck_gate_throughput_preview_hypothesize_sequence_is_applied(self):
        """Repeated hypothesize calls on TruckGateThroughputPreview must never be served from the cache."""
        preview = TruckGateThroughputPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_sequence_applied(
            preview, [preview.inbound_and_outbound_vehicle_capacity_preview]
        )

    def test_vehicle_capacity_exceeded_preview_hypothesize_sequence_is_applied(self):
        """Repeated hypothesize calls on VehicleCapacityExceededPreview must never be served from the cache."""
        preview = VehicleCapacityExceededPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_sequence_applied(
            preview,
            [
                preview.inbound_and_outbound_vehicle_capacity_preview,
                preview.container_flow_by_vehicle_type_preview,
            ],
        )

    # --- Leaf previews: hypothesize must invalidate queries of outer previews ---

    def test_container_flow_preview_hypothesize_refreshes_outer_preview_cache(self):
        """Hypothesizing a nested ContainerFlowByVehicleTypePreview must invalidate outer preview caches."""
        outer_preview = ModalSplitPreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        nested_preview = outer_preview.container_flow_by_vehicle_type_preview
        self._assert_query_refreshed_after_hypothesize(
            nested_preview, outer_preview.get_transshipment_and_hinterland_split
        )

    # --- Leaf previews: mutating methods must never be served from the cache ---

    def test_container_flow_preview_hypothesize_applied_after_state_restore(self):
        """Hypothesize on ContainerFlowByVehicleTypePreview must be applied even after a state restore."""
        preview = ContainerFlowByVehicleTypePreview(START_DATE, END_DATE, TRANSPORTATION_BUFFER)
        self._assert_hypothesize_applied_after_state_restore(preview)

    def test_capacity_preview_hypothesize_applied_after_state_restore(self):
        """Hypothesize on InboundAndOutboundVehicleCapacityPreview must be applied even after a state restore."""
        preview = InboundAndOutboundVehicleCapacityPreview(
            START_DATE, END_DATE, TRANSPORTATION_BUFFER
        )
        self._assert_hypothesize_applied_after_state_restore(preview)


if __name__ == "__main__":
    unittest.main()
