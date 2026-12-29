import datetime
import unittest
from unittest import mock

from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.container_dwell_time_distribution import (
    ContainerDwellTimeDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestYardCapacityPreview(unittest.TestCase):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        seed_all_distributions()
        now = datetime.datetime.now()
        self.preview = YardCapacityPreview(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
            transportation_buffer=0.2,
        )

    def test_empty(self):
        result = self.preview.get_used_yard_capacity_over_time()
        self.assertEqual(result.teu, {})
        self.assertEqual(result.containers, {})

    def test_average_capacity_without_scheduled_volume(self):
        self.assertEqual(self.preview.get_average_used_yard_capacity(), 0.0)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Empty",
            vehicle_arrives_at=self.preview.start_date,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300,
            average_inbound_container_volume=0,
            vehicle_arrives_every_k_days=-1,
        )
        self.preview.update(
            start_date=self.preview.start_date,
            end_date=self.preview.end_date,
            transportation_buffer=0.2,
        )
        self.assertEqual(self.preview.get_average_used_yard_capacity(), 0.0)

    def test_average_capacity_uses_scheduled_volume_and_scenario_duration(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 15)
        self.preview.update(start_date=start, end_date=end, transportation_buffer=0.2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Weekly",
            vehicle_arrives_at=start,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=100,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="Last day",
            vehicle_arrives_at=end,
            vehicle_arrives_at_time=datetime.time(23),
            average_vehicle_capacity=200,
            average_inbound_container_volume=200,
            vehicle_arrives_every_k_days=-1,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.barge,
            service_name="Outside",
            vehicle_arrives_at=end + datetime.timedelta(days=1),
            vehicle_arrives_at_time=datetime.time(0),
            average_vehicle_capacity=1000,
            average_inbound_container_volume=1000,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_capacity_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ) as average_dwell_time, mock.patch.object(
            self.preview, "get_used_yard_capacity_over_time",
            side_effect=AssertionError("Hourly preview must not be used"),
        ):
            result = self.preview.get_average_used_yard_capacity()
            self.assertAlmostEqual(result, 500 * 48 / (14 * 24))
            average_dwell_time.assert_called_once_with(start, end)

            self.preview.update(
                start_date=start,
                end_date=start + datetime.timedelta(days=7),
                transportation_buffer=0.2,
            )
            result = self.preview.get_average_used_yard_capacity()
            self.assertAlmostEqual(result, 200 * 48 / (7 * 24))

    def test_average_capacity_with_stored_dwell_distributions(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 11)
        self.preview.update(start_date=start, end_date=end, transportation_buffer=0.2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="One arrival",
            vehicle_arrives_at=start,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=240,
            average_inbound_container_volume=240,
            vehicle_arrives_every_k_days=-1,
        )
        ContainerDwellTimeDistribution.update(
            distribution_name="lognormal",
            average_number_of_hours=48,
            minimum_number_of_hours=0,
            maximum_number_of_hours=96,
            variance=100,
        ).execute()

        self.assertAlmostEqual(self.preview.get_average_used_yard_capacity(), 48)

        by_requirement = [
            self.preview.get_average_used_yard_capacity(storage_requirement=requirement)
            for requirement in StorageRequirement
        ]
        self.assertTrue(all(0 <= value < 48 for value in by_requirement))
        self.assertAlmostEqual(sum(by_requirement), 48)

    def test_single_schedule(self):
        arrival = datetime.datetime.now() + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )

        result = self.preview.get_used_yard_capacity_over_time(
            smoothen_peaks=False
        )
        self.assertGreater(max(result.teu.values()), 0)
        self.assertGreater(max(result.containers.values()), 0)

    def test_container_count_is_rounded_after_aggregation(self):
        arrival = datetime.datetime.now() + datetime.timedelta(days=2)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="TestDeepSeaService",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_capacity_preview."
            "ContainerDwellTimeDistributionManager."
            "get_average_container_dwell_time",
            return_value=1,
        ):
            result = self.preview.get_used_yard_capacity_over_time(
                smoothen_peaks=False
            )

        hour = arrival.replace(minute=0, second=0, microsecond=0)
        if hour in result.teu:
            self.assertEqual(result.teu[hour], 600)
            expected_containers = round(
                600 / ContainerLengthDistributionRepository.get_teu_factor()
            )
            self.assertEqual(result.containers[hour], expected_containers)
