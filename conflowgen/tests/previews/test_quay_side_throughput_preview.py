import datetime
import unittest
from unittest.mock import patch

from conflowgen import ContainerLength, ModeOfTransport
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.comparisons.quay_side_throughput_comparison import (
    QuaySideThroughputComparison,
)
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.quay_side_throughput_preview import QuaySideThroughputPreview
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestQuaySideThroughputPreview(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                ModeOfTransportDistribution,
                ContainerLengthDistribution,
                ContainerFlowGenerationProperties,
                TruckArrivalDistribution,
            ]
        )
        now = datetime.datetime.now()
        ModeOfTransportDistributionRepository().set_mode_of_transport_distributions(
            {
                ModeOfTransport.truck: {
                    ModeOfTransport.truck: 0.1,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.4,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.train: {
                    ModeOfTransport.truck: 0,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.5,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.barge: {
                    ModeOfTransport.truck: 0,
                    ModeOfTransport.train: 0,
                    ModeOfTransport.barge: 0,
                    ModeOfTransport.feeder: 0.5,
                    ModeOfTransport.deep_sea_vessel: 0.5,
                },
                ModeOfTransport.feeder: {
                    ModeOfTransport.truck: 0.2,
                    ModeOfTransport.train: 0.4,
                    ModeOfTransport.barge: 0.1,
                    ModeOfTransport.feeder: 0.15,
                    ModeOfTransport.deep_sea_vessel: 0.15,
                },
                ModeOfTransport.deep_sea_vessel: {
                    ModeOfTransport.truck: 0.2,
                    ModeOfTransport.train: 0.4,
                    ModeOfTransport.barge: 0.1,
                    ModeOfTransport.feeder: 0.15,
                    ModeOfTransport.deep_sea_vessel: 0.15,
                },
            }
        )
        ContainerLengthDistributionRepository().set_distribution(
            {
                ContainerLength.twenty_feet: 0,
                ContainerLength.forty_feet: 1,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=now, end_date=now + datetime.timedelta(weeks=2)
        )  # mostly use default values

        self.preview = QuaySideThroughputPreview(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
            transportation_buffer=0.0,
        )

    def test_empty(self):
        volume = self.preview.get_quay_side_throughput()
        volume_i = volume.inbound
        volume_o = volume.outbound
        volume_i_teu = volume_i.teu
        volume_i_box = volume_i.containers
        volume_o_teu = volume_o.teu
        volume_o_box = volume_o.containers
        self.assertEqual(volume_i_teu, 0)
        self.assertEqual(volume_i_box, 0)
        self.assertEqual(volume_o_teu, 0)
        self.assertEqual(volume_o_box, 0)

    def test_one_feeder(self):
        one_week_later = datetime.datetime.now() + datetime.timedelta(weeks=1)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=one_week_later.date(),
            vehicle_arrives_at_time=one_week_later.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=-1,
        )
        volume = self.preview.get_quay_side_throughput()
        volume_i = volume.inbound
        volume_o = volume.outbound
        volume_i_teu = volume_i.teu
        volume_i_box = volume_i.containers
        volume_o_teu = volume_o.teu
        volume_o_box = volume_o.containers
        self.assertAlmostEqual(volume_i_teu, 150)
        self.assertAlmostEqual(volume_i_box, 75)
        self.assertAlmostEqual(volume_o_teu, 72)
        self.assertAlmostEqual(volume_o_box, 36)

    def test_throughput_over_time_includes_truck_exports(self):
        self.preview = QuaySideThroughputPreview(
            start_date=datetime.date(2025, 1, 29),
            end_date=datetime.date(2025, 2, 7),
            transportation_buffer=0.0,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 30),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=7,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="Train",
            vehicle_arrives_at=datetime.date(2025, 2, 1),
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=100,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        daily = self.preview.get_throughput_over_time()
        self.assertEqual(daily[datetime.datetime(2025, 1, 29)], 0)
        self.assertEqual(daily[datetime.datetime(2025, 2, 7)], 0)
        self.assertAlmostEqual(daily[datetime.datetime(2025, 1, 30)], 111)
        self.assertAlmostEqual(daily[datetime.datetime(2025, 1, 31)], 0)
        self.assertAlmostEqual(daily[datetime.datetime(2025, 2, 1)], 50)
        self.assertAlmostEqual(daily[datetime.datetime(2025, 2, 6)], 111)
        weekly = self.preview.get_throughput_over_time("week")
        self.assertEqual(weekly[datetime.datetime(2025, 1, 20)], 0)
        self.assertEqual(weekly[datetime.datetime(2025, 2, 10)], 0)
        self.assertAlmostEqual(weekly[datetime.datetime(2025, 1, 27)], 161)
        self.assertAlmostEqual(weekly[datetime.datetime(2025, 2, 3)], 111)
        monthly = self.preview.get_throughput_over_time("month")
        self.assertEqual(monthly[datetime.datetime(2024, 12, 1)], 0)
        self.assertEqual(monthly[datetime.datetime(2025, 3, 1)], 0)
        self.assertAlmostEqual(monthly[datetime.datetime(2025, 1, 1)], 111)
        self.assertAlmostEqual(monthly[datetime.datetime(2025, 2, 1)], 161)
        for period in ("day", "week", "month"):
            with self.subTest(period=period):
                inbound = self.preview.get_throughput_over_time(period, "inbound")
                outbound = self.preview.get_throughput_over_time(period, "outbound")
                both = self.preview.get_throughput_over_time(period, "both")
                self.assertEqual(inbound.keys(), both.keys())
                self.assertEqual(outbound.keys(), both.keys())
                for window, total in both.items():
                    self.assertAlmostEqual(inbound[window] + outbound[window], total)
                self.assertAlmostEqual(sum(inbound.values()), 150)
                self.assertAlmostEqual(sum(outbound.values()), 122)
        daily_inbound = self.preview.get_throughput_over_time(direction="inbound")
        daily_outbound = self.preview.get_throughput_over_time(direction="outbound")
        self.assertAlmostEqual(daily_inbound[datetime.datetime(2025, 2, 1)], 0)
        self.assertAlmostEqual(daily_outbound[datetime.datetime(2025, 2, 1)], 50)
        aggregate = self.preview.get_quay_side_throughput()
        self.assertAlmostEqual(sum(daily.values()), (aggregate.inbound.teu + aggregate.outbound.teu) / 2)

    def test_comparison_recalculates_padding_outside_preview_horizon(self):
        self.preview = QuaySideThroughputPreview(
            start_date=datetime.date(2025, 1, 11),
            end_date=datetime.date(2025, 1, 12),
            transportation_buffer=0,
        )
        for day in (10, 11, 12, 13):
            Schedule.create(
                vehicle_type=ModeOfTransport.feeder,
                service_name=str(day),
                vehicle_arrives_at=datetime.date(2025, 1, day),
                vehicle_arrives_at_time=datetime.time(12),
                average_vehicle_capacity=100,
                average_inbound_container_volume=100,
                vehicle_arrives_every_k_days=-1,
            )
        previous = datetime.datetime(2025, 1, 10)
        current = datetime.datetime(2025, 1, 11)
        following = datetime.datetime(2025, 1, 13)
        preview = self.preview.get_throughput_over_time(direction="inbound")
        self.assertEqual(preview[previous], 0)
        self.assertEqual(preview[following], 0)
        with patch(
            "conflowgen.comparisons.quay_side_throughput_comparison.QuaySideThroughputAnalysis.get_throughput_over_time",
            return_value={current: 50},
        ):
            result = QuaySideThroughputComparison(self.preview, direction="inbound").get_comparison()
        self.assertEqual(result.preview.loc[previous], 50)
        self.assertEqual(result.preview.loc[current], 50)
        self.assertEqual(result.preview.loc[following], 50)
        self.assertEqual(self.preview.start_date, datetime.date(2025, 1, 11))

    def test_throughput_over_time_invalid_direction(self):
        with self.assertRaisesRegex(ValueError, "Invalid direction"):
            self.preview.get_throughput_over_time(direction="invalid")

    def test_throughput_over_time_no_schedules_by_direction(self):
        for direction in ("inbound", "outbound", "both"):
            with self.subTest(direction=direction):
                self.assertEqual(self.preview.get_throughput_over_time(direction=direction), {})

    def test_truck_exports_use_hypothesized_distribution(self):
        arrival = self.preview.start_date + datetime.timedelta(days=1)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Feeder",
            vehicle_arrives_at=arrival,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=-1,
        )
        initial_movements = self.preview.get_throughput_over_time()
        distribution = ModeOfTransportDistributionRepository().get_distribution()
        distribution[ModeOfTransport.feeder][ModeOfTransport.truck] = 0.1
        distribution[ModeOfTransport.feeder][ModeOfTransport.train] = 0.5
        distribution[ModeOfTransport.truck][ModeOfTransport.truck] = 0.5
        distribution[ModeOfTransport.truck][ModeOfTransport.deep_sea_vessel] = 0.1
        self.preview.hypothesize_with_mode_of_transport_distribution(distribution)

        movements = self.preview.get_throughput_over_time()
        self.assertNotEqual(sum(initial_movements.values()), sum(movements.values()))
        self.assertAlmostEqual(sum(movements.values()), 101.25)
        aggregate = self.preview.get_quay_side_throughput()
        self.assertAlmostEqual(sum(movements.values()), (aggregate.inbound.teu + aggregate.outbound.teu) / 2)

    def test_multiple_quayside_vehicles(self):
        """Test with both deep_sea_vessel and feeder (both are quayside vehicles)."""
        one_week_later = datetime.datetime.now() + datetime.timedelta(weeks=1)
        # Deep sea vessel (quayside)
        Schedule.create(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="TestDeepSeaService",
            vehicle_arrives_at=one_week_later.date(),
            vehicle_arrives_at_time=one_week_later.time(),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=500,
            vehicle_arrives_every_k_days=-1,
        )
        # Feeder (also quayside)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=one_week_later.date(),
            vehicle_arrives_at_time=one_week_later.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=-1,
        )
        volume = self.preview.get_quay_side_throughput()
        # Both deep_sea_vessel and feeder are in QUAY_SIDE_VEHICLES
        # Total inbound TEU from quayside vehicles should be 500 + 150 = 650
        self.assertAlmostEqual(volume.inbound.teu, 650)
        # Outbound depends on the mode of transport distribution
        self.assertGreater(volume.outbound.teu, 0)
