import datetime
import unittest

from conflowgen import ContainerLength, ModeOfTransport
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.domain_models.distribution_models.mode_of_transport_distribution import (
    ModeOfTransportDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.rail_gate_throughput_preview import RailGateThroughputPreview
from conflowgen.previews.rail_gate_throughput_preview_report import (
    RailGateThroughputPreviewReport,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestRailGateThroughputPreview(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                ModeOfTransportDistribution,
                ContainerLengthDistribution,
                ContainerFlowGenerationProperties,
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
                ContainerLength.twenty_feet: 1,
                ContainerLength.forty_feet: 0,
                ContainerLength.forty_five_feet: 0,
                ContainerLength.other: 0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=now, end_date=now + datetime.timedelta(weeks=2)
        )  # mostly use default values
        self.preview = RailGateThroughputPreview(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
            transportation_buffer=0.0,
        )

    def test_get_daily_teu(self):
        two_days_later = datetime.datetime.now() + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        daily_teu = self.preview.get_daily_teu()
        # The single train brings 100 TEU and, as flows are balanced, takes 100 TEU away within 14 days
        self.assertAlmostEqual(daily_teu.inbound, 100 / 14)
        self.assertAlmostEqual(daily_teu.outbound, 100 / 14)

    def test_get_daily_teu_over_time(self):
        now = datetime.datetime.now()
        two_days_later = now + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TestTrainService",
            vehicle_arrives_at=two_days_later.date(),
            vehicle_arrives_every_k_days=-1,
            vehicle_arrives_at_time=two_days_later.time(),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=100,
        )
        daily_teu_over_time = self.preview.get_daily_teu_over_time()
        # The single train arrives two days later with 100 TEU inbound and outbound
        arrival_date = two_days_later.date()
        self.assertIn(arrival_date, daily_teu_over_time)
        self.assertAlmostEqual(daily_teu_over_time[arrival_date].inbound, 100)
        self.assertAlmostEqual(daily_teu_over_time[arrival_date].outbound, 100)
        # All other days should have 0 TEU
        for date, teu in daily_teu_over_time.items():
            if date != arrival_date:
                self.assertAlmostEqual(teu.inbound, 0)
                self.assertAlmostEqual(teu.outbound, 0)

    def test_report_as_text(self):
        report = RailGateThroughputPreviewReport().get_report_as_text()
        self.assertIn("average inbound rail gate throughput", report)
