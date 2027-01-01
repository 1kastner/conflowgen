import datetime
import unittest
from types import SimpleNamespace
from unittest import mock

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.application.services.truck_export_estimation_service import (
    get_truck_export_estimates,
)
from conflowgen.comparisons.yard_capacity_comparison import YardCapacityComparison
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.container_dwell_time_distribution import (
    ContainerDwellTimeDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_length_distribution_repository import (
    ContainerLengthDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.mode_of_transport_distribution_repository import (
    ModeOfTransportDistributionRepository,
)
from conflowgen.domain_models.distribution_repositories.storage_requirement_distribution_repository import (
    StorageRequirementDistributionRepository,
)
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.yard_capacity_preview import YardCapacityPreview
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview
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
        )

    def test_empty(self):
        result = self.preview.get_used_yard_capacity_over_time()
        self.assertEqual(result.teu, {})
        self.assertEqual(result.containers, {})

    def test_truck_delivered_exports_occupy_yard_before_loading(self):
        start, end = datetime.date(2025, 1, 1), datetime.date(2025, 1, 11)
        self.preview.update(start_date=start, end_date=end)
        distribution = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.feeder if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        ModeOfTransportDistributionRepository.set_mode_of_transport_distributions(distribution)
        ContainerLengthDistributionRepository.set_distribution({
            length: float(length == ContainerLength.twenty_feet) for length in ContainerLength
        })
        ContainerDwellTimeDistribution.update(
            distribution_name="uniform", average_number_of_hours=24,
            minimum_number_of_hours=0, maximum_number_of_hours=48, variance=100,
        ).where(
            (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.truck)
            & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.feeder)
        ).execute()
        ContainerDwellTimeDistribution.update(
            distribution_name="lognormal", average_number_of_hours=48,
            minimum_number_of_hours=0, maximum_number_of_hours=96, variance=100,
        ).where(
            (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.feeder)
            & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.truck)
        ).execute()
        DataSummariesCache.reset_cache()
        arrival = datetime.datetime(2025, 1, 6, 12)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=arrival.date(), vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=300, average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        self.assertAlmostEqual(ContainerDwellTimeDistributionManager.get_average_container_dwell_time(start, end), 36)
        result = self.preview.get_used_yard_capacity_over_time()
        overlapping = self.preview.get_used_yard_capacity_over_time(smoothen_peaks=False)
        average = self.preview.get_average_used_yard_capacity()

        self.assertEqual(result.teu[arrival - datetime.timedelta(hours=24)], 300)
        self.assertEqual(result.containers[arrival - datetime.timedelta(hours=24)], 300)
        self.assertEqual(result.teu[arrival], 300)
        self.assertEqual(overlapping.teu[arrival], 600)
        self.assertEqual(result.teu[arrival + datetime.timedelta(hours=48)], 0)
        self.assertAlmostEqual(average, 300 * (48 + 24) / 240)

        future_arrival = datetime.datetime(2025, 1, 12, 12)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Future feeder",
            vehicle_arrives_at=future_arrival.date(), vehicle_arrives_at_time=future_arrival.time(),
            average_vehicle_capacity=300, average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch.object(self.preview, "_get_average_container_dwell_time", return_value=48):
            buffered = self.preview._get_used_yard_capacity_over_time(
                "all", True, start, end, include_prior_arrivals=True
            )
        self.assertEqual(buffered.teu[future_arrival - datetime.timedelta(hours=12)], 300)

        transshipment = {mode: row.copy() for mode, row in distribution.items()}
        transshipment[ModeOfTransport.feeder] = {
            mode: float(mode == ModeOfTransport.feeder) for mode in ModeOfTransport
        }
        self.preview.hypothesize_with_mode_of_transport_distribution(transshipment)
        with mock.patch.object(self.preview, "_get_average_container_dwell_time", return_value=48):
            transshipment_result = self.preview.get_used_yard_capacity_over_time()
            transshipment_average = self.preview.get_average_used_yard_capacity()
        self.assertEqual(transshipment_result.teu.get(arrival - datetime.timedelta(hours=24), 0), 0)
        self.assertEqual(transshipment_result.teu[arrival], 300)
        self.assertAlmostEqual(transshipment_average, 300 * 48 / 240)
        self.assertEqual(ModeOfTransportDistributionRepository.get_distribution(), distribution)

    def test_export_loads_follow_destination_and_vehicle_capacity(self):
        self.preview.update(start_date=datetime.date(2025, 1, 1), end_date=datetime.date(2025, 1, 11))
        distribution = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.train if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        ModeOfTransportDistributionRepository.set_mode_of_transport_distributions(distribution)
        ContainerDwellTimeDistribution.update(
            distribution_name="uniform", average_number_of_hours=12,
            minimum_number_of_hours=0, maximum_number_of_hours=24, variance=50,
        ).where(
            (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.truck)
            & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.train)
        ).execute()
        DataSummariesCache.reset_cache()
        for service, mode, day, capacity, volume in (
            ("feeder", ModeOfTransport.feeder, 3, 400, 400),
            ("small train", ModeOfTransport.train, 8, 100, 0),
            ("large train", ModeOfTransport.train, 9, 300, 0),
        ):
            Schedule.create(
                vehicle_type=mode, service_name=service, vehicle_arrives_at=datetime.date(2025, 1, day),
                vehicle_arrives_at_time=datetime.time(12), average_vehicle_capacity=capacity,
                average_inbound_container_volume=volume, vehicle_arrives_every_k_days=-1,
            )
        with mock.patch.object(self.preview, "_get_average_container_dwell_time", return_value=24):
            result = self.preview.get_used_yard_capacity_over_time()

        self.assertEqual(result.teu[datetime.datetime(2025, 1, 8, 0)], 100)
        self.assertEqual(result.teu[datetime.datetime(2025, 1, 9, 0)], 300)

        throughput = YardThroughputPreview(datetime.date(2025, 1, 1), datetime.date(2025, 1, 11), 0)
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            inbound = throughput.get_throughput_over_time(direction="inbound")
            outbound = throughput.get_throughput_over_time(direction="outbound")
        self.assertAlmostEqual(sum(inbound.values()), 800)
        self.assertGreater(inbound[datetime.datetime(2025, 1, 8)], 100)
        self.assertGreater(inbound[datetime.datetime(2025, 1, 9)], 0)
        self.assertLess(inbound[datetime.datetime(2025, 1, 9)], 300)
        self.assertGreaterEqual(outbound[datetime.datetime(2025, 1, 8)], 100)
        self.assertGreaterEqual(outbound[datetime.datetime(2025, 1, 9)], 300)
        self.assertEqual(throughput.get_average_throughput(), 80)

    def test_comparison_buffer_includes_stays_from_before_the_buffer(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 15)
        self.preview.update(start_date=start, end_date=end)
        for arrival in (datetime.date(2024, 12, 29), datetime.date(2025, 1, 5)):
            Schedule.create(
                vehicle_type=ModeOfTransport.feeder,
                service_name=str(arrival),
                vehicle_arrives_at=arrival,
                vehicle_arrives_at_time=datetime.time(12),
                average_vehicle_capacity=100,
                average_inbound_container_volume=100,
                vehicle_arrives_every_k_days=-1,
            )
        analysis = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(
                teu={datetime.datetime(2025, 1, 2, 13): 0}
            )
        )
        with mock.patch.object(self.preview, "_get_average_container_dwell_time", return_value=120), mock.patch.object(
            self.preview, "_get_export_estimates", return_value={}
        ):
            result = YardCapacityComparison(self.preview, analysis).get_comparison()

        self.assertEqual(result.preview.loc[datetime.datetime(2025, 1, 2, 12)], 100)
        self.assertEqual(result.preview.loc[datetime.datetime(2025, 1, 2, 13)], 100)
        self.assertEqual((self.preview.start_date, self.preview.end_date), (start, end))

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
        )
        self.assertEqual(self.preview.get_average_used_yard_capacity(), 0.0)

    def test_average_capacity_uses_scheduled_volume_and_scenario_duration(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 15)
        self.preview.update(start_date=start, end_date=end)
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
            "AverageContainerDwellTimeCalculatorService.get_average_container_dwell_time",
            return_value=48,
        ) as average_dwell_time, mock.patch.object(self.preview, "_get_export_estimates", return_value={}), mock.patch.object(
            self.preview, "get_used_yard_capacity_over_time",
            side_effect=AssertionError("Hourly preview must not be used"),
        ):
            result = self.preview.get_average_used_yard_capacity()
            self.assertAlmostEqual(result, 500 * 48 / (14 * 24))
            average_dwell_time.assert_called_once_with(
                start, end, mode_of_transport_distribution=None,
                delivering_vehicle_types=ModeOfTransport.get_scheduled_vehicles(),
            )

            self.preview.update(
                start_date=start,
                end_date=start + datetime.timedelta(days=7),
            )
            result = self.preview.get_average_used_yard_capacity()
            self.assertAlmostEqual(result, 200 * 48 / (7 * 24))

    def test_average_capacity_with_stored_dwell_distributions(self):
        start = datetime.date(2025, 1, 1)
        end = datetime.date(2025, 1, 11)
        self.preview.update(start_date=start, end_date=end)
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

        truck_share = ModeOfTransportDistributionRepository.get_distribution()[ModeOfTransport.feeder][ModeOfTransport.truck]
        self.assertAlmostEqual(self.preview.get_average_used_yard_capacity(), 48 * (1 + truck_share))

        by_requirement = [
            self.preview.get_average_used_yard_capacity(storage_requirement=requirement)
            for requirement in StorageRequirement
        ]
        self.assertTrue(all(0 <= value < 48 * (1 + truck_share) for value in by_requirement))
        self.assertAlmostEqual(sum(by_requirement), 48 * (1 + truck_share))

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
            "AverageContainerDwellTimeCalculatorService."
            "get_average_container_dwell_time",
            return_value=1,
        ), mock.patch.object(self.preview, "_get_export_estimates", return_value={}):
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

    def test_storage_requirement_shares_account_for_container_length(self):
        start = datetime.date(2025, 1, 1)
        self.preview.update(start_date=start, end_date=datetime.date(2025, 1, 15))
        ContainerLengthDistributionRepository.set_distribution({
            ContainerLength.twenty_feet: 0.5,
            ContainerLength.forty_feet: 0.5,
            ContainerLength.forty_five_feet: 0,
            ContainerLength.other: 0,
        })
        StorageRequirementDistributionRepository().set_distribution({
            container_length: {
                storage_requirement: float(storage_requirement == (
                    StorageRequirement.reefer
                    if container_length == ContainerLength.forty_feet
                    else StorageRequirement.standard
                ))
                for storage_requirement in StorageRequirement
            }
            for container_length in ContainerLength
        })
        DataSummariesCache.reset_cache()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="Mixed lengths",
            vehicle_arrives_at=start,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=150,
            average_inbound_container_volume=150,
            vehicle_arrives_every_k_days=-1,
        )

        result = self.preview.get_used_yard_capacity_over_time(
            storage_requirement=StorageRequirement.reefer
        )

        self.assertAlmostEqual(max(result.teu.values()), 100)
        self.assertEqual(max(result.containers.values()), 50)
        self.assertAlmostEqual(
            self.preview.get_average_used_yard_capacity(storage_requirement=StorageRequirement.reefer),
            self.preview.get_average_used_yard_capacity() * 2 / 3,
        )

    def test_truck_export_dwell_time_uses_container_shares(self):
        start, end = datetime.date(2025, 1, 1), datetime.date(2025, 1, 11)
        distribution = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.feeder if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        ContainerLengthDistributionRepository.set_distribution({
            length: 0.5 if length in (ContainerLength.twenty_feet, ContainerLength.forty_feet) else 0.0
            for length in ContainerLength
        })
        StorageRequirementDistributionRepository().set_distribution({
            length: {
                requirement: float(requirement == (
                    StorageRequirement.standard if length == ContainerLength.twenty_feet else StorageRequirement.reefer
                ))
                for requirement in StorageRequirement
            }
            for length in ContainerLength
        })
        for requirement, maximum in ((StorageRequirement.standard, 20), (StorageRequirement.reefer, 60)):
            ContainerDwellTimeDistribution.update(
                distribution_name="uniform", average_number_of_hours=maximum / 2,
                minimum_number_of_hours=0, maximum_number_of_hours=maximum, variance=10,
            ).where(
                (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.truck)
                & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.feeder)
                & (ContainerDwellTimeDistribution.storage_requirement == requirement)
            ).execute()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 6), vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300, average_inbound_container_volume=150, vehicle_arrives_every_k_days=-1,
        )

        estimates = get_truck_export_estimates(start, end, distribution)

        self.assertEqual(estimates[ModeOfTransport.feeder], (150, 300, 20))

    def test_storage_teu_share_preserves_tolerated_frequency_totals(self):
        ContainerLengthDistributionRepository.set_distribution({
            length: 0.5 if length in (ContainerLength.twenty_feet, ContainerLength.forty_feet) else 0.0
            for length in ContainerLength
        })
        StorageRequirementDistributionRepository().set_distribution({
            length: {
                requirement: (
                    0.995 if length == ContainerLength.twenty_feet and requirement == StorageRequirement.standard
                    else float(length != ContainerLength.twenty_feet and requirement == StorageRequirement.reefer)
                )
                for requirement in StorageRequirement
            }
            for length in ContainerLength
        })
        DataSummariesCache.reset_cache()

        teu, containers = self.preview._get_storage_fractions({StorageRequirement.reefer})

        self.assertAlmostEqual(teu, 2 / 3)
        self.assertAlmostEqual(containers, 0.5)

    def test_hypothesis_changes_dwell_time_weighting(self):
        start = datetime.date(2025, 1, 1)
        self.preview.update(start_date=start, end_date=datetime.date(2025, 1, 11))
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="One arrival",
            vehicle_arrives_at=start,
            vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=240,
            average_inbound_container_volume=240,
            vehicle_arrives_every_k_days=-1,
        )
        for picked_up_by, hours in ((ModeOfTransport.train, 24), (ModeOfTransport.barge, 72)):
            ContainerDwellTimeDistribution.update(
                distribution_name="lognormal",
                average_number_of_hours=hours,
                minimum_number_of_hours=0,
                maximum_number_of_hours=96,
                variance=100,
            ).where(ContainerDwellTimeDistribution.picked_up_by == picked_up_by).execute()

        for picked_up_by, hours in ((ModeOfTransport.train, 24), (ModeOfTransport.barge, 72)):
            self.preview.hypothesize_with_mode_of_transport_distribution({
                delivered_by: {
                    mode_of_transport: float(mode_of_transport == picked_up_by)
                    for mode_of_transport in ModeOfTransport
                }
                for delivered_by in ModeOfTransport
            })
            self.assertAlmostEqual(self.preview.get_average_used_yard_capacity(), hours)
            result = self.preview.get_used_yard_capacity_over_time(smoothen_peaks=False)
            occupied_hours = sum(teu > 0 for teu in result.teu.values())
            self.assertEqual(occupied_hours, hours + 1)
