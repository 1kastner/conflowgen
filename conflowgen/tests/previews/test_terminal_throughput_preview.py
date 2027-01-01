import datetime
import unittest
from unittest.mock import patch

from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.descriptive_datatypes import (
    AreaThroughput,
    ContainerVolumeByVehicleType,
    DirectionalThroughput,
    OutboundUsedAndMaximumCapacity,
    TerminalThroughputAnalysisResult,
    TerminalThroughputComparison,
    YardThroughputByFlowDirection,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_seeders import (
    container_length_distribution_seeder,
    mode_of_transport_distribution_seeder,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.terminal_throughput_preview import TerminalThroughputPreview
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestTerminalThroughputPreview(unittest.TestCase):
    def setUp(self):
        DataSummariesCache.reset_cache()

    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_yard_counts_all_inbound_containers_once(self, capacity_preview):
        inbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 100, ModeOfTransport.train: 20, ModeOfTransport.truck: 25},
            containers={ModeOfTransport.feeder: 60, ModeOfTransport.train: 12, ModeOfTransport.truck: 10},
        )
        outbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 70, ModeOfTransport.train: 30, ModeOfTransport.truck: 40},
            containers={ModeOfTransport.feeder: 35, ModeOfTransport.train: 13, ModeOfTransport.truck: 25},
        )
        capacity_preview.return_value.get_inbound_capacity_of_vehicles.return_value = inbound
        capacity_preview.return_value.get_outbound_capacity_of_vehicles.return_value = (
            OutboundUsedAndMaximumCapacity(used=outbound, maximum=outbound)
        )
        preview = TerminalThroughputPreview(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
            transportation_buffer=0.2,
        )

        self.assertEqual(
            TerminalThroughputComparison(
                quayside=AreaThroughput(9.5, 17),
                yard=AreaThroughput(8.2, 14.5),
                truck_gate=AreaThroughput(3.5, 6.5),
                rail_gate=AreaThroughput(2.5, 5),
            ),
            preview.get_throughput_comparison(),
        )
        self.assertEqual(
            AreaThroughput(57.4, 101.5),
            preview.get_throughput_comparison(period="week").yard,
        )

    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_invalid_period_is_rejected_before_calculating(self, capacity_preview):
        preview = TerminalThroughputPreview(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
            transportation_buffer=0.2,
        )

        with self.assertRaisesRegex(ValueError, "Invalid period 'invalid'"):
            preview.get_throughput_comparison(period="invalid")

        capacity_preview.return_value.get_inbound_capacity_of_vehicles.assert_not_called()

    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_breakdown_preserves_totals_and_uses_hypothesized_distribution(self, capacity_class):
        capacity = capacity_class.return_value
        inbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 100, ModeOfTransport.train: 20, ModeOfTransport.truck: 25},
            containers={ModeOfTransport.feeder: 60, ModeOfTransport.train: 12, ModeOfTransport.truck: 10},
        )
        outbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.feeder: 70, ModeOfTransport.train: 30, ModeOfTransport.truck: 40},
            containers={ModeOfTransport.feeder: 35, ModeOfTransport.train: 13, ModeOfTransport.truck: 25},
        )
        capacity.get_inbound_capacity_of_vehicles.return_value = inbound
        capacity.get_outbound_capacity_of_vehicles.return_value = OutboundUsedAndMaximumCapacity(
            used=outbound, maximum=outbound
        )
        distribution = {
            mode: {pickup: 0.0 for pickup in ModeOfTransport}
            for mode in ModeOfTransport
        }
        distribution[ModeOfTransport.feeder][ModeOfTransport.truck] = 0.6
        distribution[ModeOfTransport.feeder][ModeOfTransport.feeder] = 0.4
        distribution[ModeOfTransport.train][ModeOfTransport.feeder] = 0.5
        distribution[ModeOfTransport.truck][ModeOfTransport.barge] = 1.0
        capacity.mode_of_transport_distribution = distribution
        preview = TerminalThroughputPreview(
            start_date=datetime.date(2021, 12, 1),
            end_date=datetime.date(2021, 12, 11),
            transportation_buffer=0.2,
        )

        breakdown = preview.get_throughput_breakdown()
        self.assertEqual(
            TerminalThroughputAnalysisResult(
                quayside=DirectionalThroughput(AreaThroughput(6, 10), AreaThroughput(3.5, 7)),
                yard=YardThroughputByFlowDirection(
                    import_flow=AreaThroughput(3.6, 6),
                    export_flow=AreaThroughput(1.2, 2),
                    transshipment_flow=AreaThroughput(2.4, 4),
                    undefined=AreaThroughput(1, 2.5),
                ),
                truck_gate=DirectionalThroughput(AreaThroughput(1, 2.5), AreaThroughput(2.5, 4)),
                rail_gate=DirectionalThroughput(AreaThroughput(1.2, 2), AreaThroughput(1.3, 3)),
            ),
            breakdown,
        )
        totals = preview.get_throughput_comparison()
        self.assertAlmostEqual(totals.yard.containers, sum(area.containers for area in breakdown.yard))
        self.assertAlmostEqual(totals.yard.teu, sum(area.teu for area in breakdown.yard))

        updated_distribution = {mode: row.copy() for mode, row in distribution.items()}
        for mode, row in updated_distribution.items():
            if not sum(row.values()):
                row[mode] = 1.0
        updated_distribution[ModeOfTransport.train][ModeOfTransport.feeder] = 1.0
        updated_distribution[ModeOfTransport.feeder][ModeOfTransport.truck] = 0.0
        updated_distribution[ModeOfTransport.feeder][ModeOfTransport.feeder] = 1.0
        capacity.hypothesize_with_mode_of_transport_distribution.side_effect = (
            lambda value: setattr(capacity, "mode_of_transport_distribution", value)
        )
        preview.hypothesize_with_mode_of_transport_distribution(updated_distribution)
        updated = preview.get_throughput_breakdown(period="week")
        self.assertEqual(0, updated.yard.import_flow.containers)
        self.assertAlmostEqual(42, updated.yard.transshipment_flow.containers)

        preview.update(datetime.date(2021, 12, 2), datetime.date(2021, 12, 12), 0.4)
        preview.get_throughput_breakdown()
        capacity.update.assert_called_with(
            start_date=datetime.date(2021, 12, 2),
            end_date=datetime.date(2021, 12, 12),
            transportation_buffer=0.4,
        )

    @patch("conflowgen.previews.terminal_throughput_preview.InboundAndOutboundVehicleCapacityPreview")
    def test_breakdown_rejects_missing_distribution_for_nonzero_volume(self, capacity_class):
        capacity = capacity_class.return_value
        inbound = ContainerVolumeByVehicleType(
            teu={ModeOfTransport.train: 10}, containers={ModeOfTransport.train: 5}
        )
        capacity.get_inbound_capacity_of_vehicles.return_value = inbound
        capacity.get_outbound_capacity_of_vehicles.return_value = OutboundUsedAndMaximumCapacity(
            used=inbound, maximum=inbound
        )
        capacity.mode_of_transport_distribution = {ModeOfTransport.train: {ModeOfTransport.truck: 0}}
        preview = TerminalThroughputPreview(datetime.date(2021, 12, 1), datetime.date(2021, 12, 11), 0.2)
        with self.assertRaisesRegex(ValueError, "No outbound transport distribution for train"):
            preview.get_throughput_breakdown()

    def test_breakdown_with_database_and_hypothesis(self):
        database = setup_sqlite_in_memory_db()
        database.create_tables([Schedule, ModeOfTransportDistribution, ContainerLengthDistribution])
        mode_of_transport_distribution_seeder.seed()
        container_length_distribution_seeder.seed()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Feeder",
            vehicle_arrives_at=datetime.date(2021, 12, 3),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        preview = TerminalThroughputPreview(datetime.date(2021, 12, 1), datetime.date(2021, 12, 11), 0.2)
        initial = preview.get_throughput_breakdown()
        self.assertAlmostEqual(30, initial.quayside.inbound.teu)
        self.assertGreater(initial.yard.import_flow.teu, 0)
        self.assertAlmostEqual(
            preview.get_throughput_comparison().yard.teu,
            sum(area.teu for area in initial.yard),
        )

        distribution = {
            mode: row.copy() for mode, row in preview.capacity_preview.mode_of_transport_distribution.items()
        }
        distribution[ModeOfTransport.feeder] = {
            mode: float(mode == ModeOfTransport.feeder) for mode in ModeOfTransport
        }
        preview.hypothesize_with_mode_of_transport_distribution(distribution)
        hypothesized = preview.get_throughput_breakdown()
        self.assertEqual(0, hypothesized.yard.import_flow.teu)
        self.assertAlmostEqual(30, hypothesized.yard.transshipment_flow.teu)

        preview.update(datetime.date(2021, 12, 4), datetime.date(2021, 12, 14), 0.2)
        updated = preview.get_throughput_breakdown()
        self.assertEqual(0, updated.quayside.inbound.teu)
        self.assertEqual(0, sum(area.teu for area in updated.yard))
