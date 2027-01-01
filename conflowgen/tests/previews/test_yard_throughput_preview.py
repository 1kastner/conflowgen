import datetime
from unittest import mock

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.comparisons.yard_throughput_comparison import YardThroughputComparison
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
from conflowgen.previews.yard_throughput_preview import YardThroughputPreview
from conflowgen.previews.yard_throughput_preview_report import (
    YardThroughputPreviewReport,
)
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestYardThroughputPreview(UnitTestCaseWithMatplotlib):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        seed_all_distributions()
        ModeOfTransportDistributionRepository.set_mode_of_transport_distributions({
            delivered: {picked_up: float(picked_up == ModeOfTransport.feeder) for picked_up in ModeOfTransport}
            for delivered in ModeOfTransport
        })
        # Use a fixed container length distribution: all 20-foot containers (1 TEU each)
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 1.0,
                ContainerLength.forty_feet: 0.0,
                ContainerLength.forty_five_feet: 0.0,
                ContainerLength.other: 0.0,
            }
        )
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2025, 1, 1),
            end_date=datetime.datetime(2025, 1, 15),
        )
        self.preview = YardThroughputPreview(
            start_date=datetime.date(2025, 1, 1),
            end_date=datetime.date(2025, 1, 15),
            transportation_buffer=0.0,
        )

    def test_with_no_schedules(self):
        result = self.preview.get_throughput_over_time()
        self.assertEqual({}, result)
        self.assertEqual({}, self.preview.get_throughput_over_time(unit="containers"))
        self.assertEqual(0.0, self.preview.get_average_throughput(unit="containers"))

    def test_truck_exports_enter_before_loading_and_leave_on_arrival(self):
        stored_distribution = ModeOfTransportDistributionRepository.get_distribution()
        truck_exports = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.feeder if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        ContainerLengthDistributionRepository.set_distribution({
            length: float(length == ContainerLength.forty_feet) for length in ContainerLength
        })
        ContainerDwellTimeDistribution.update(
            distribution_name="uniform", average_number_of_hours=48,
            minimum_number_of_hours=0, maximum_number_of_hours=96, variance=100,
        ).where(
            (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.truck)
            & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.feeder)
        ).execute()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 6), vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
        )
        self.preview.hypothesize_with_mode_of_transport_distribution(truck_exports)
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            inbound = self.preview.get_throughput_over_time(direction="inbound")
            outbound = self.preview.get_throughput_over_time(direction="outbound")
            both_containers = self.preview.get_throughput_over_time(unit="containers")
            self.assertAlmostEqual(sum(inbound.values()), 200)
            self.assertAlmostEqual(sum(outbound.values()), 200)
            self.assertAlmostEqual(sum(both_containers.values()), 200)
            self.assertGreater(sum(value for day, value in inbound.items() if day.date() < datetime.date(2025, 1, 6)), 0)
            self.assertGreaterEqual(outbound[datetime.datetime(2025, 1, 6)], 100)
            self.assertGreater(sum(value > 0 for day, value in outbound.items() if day.date() > datetime.date(2025, 1, 6)), 1)
            self.assertAlmostEqual(self.preview.get_average_throughput(), 200 / 14)
            self.assertAlmostEqual(self.preview.get_average_throughput(unit="containers"), 100 / 14)

            self.preview.hypothesize_with_mode_of_transport_distribution(stored_distribution)
            transshipment = self.preview.get_throughput_over_time(direction="inbound")
            self.assertEqual(transshipment, {datetime.datetime(2025, 1, 6): 100})
            self.assertAlmostEqual(self.preview.get_average_throughput(), 100 / 14)
        self.assertEqual(ModeOfTransportDistributionRepository.get_distribution(), stored_distribution)

    def test_buffer_considers_truck_arrivals_for_future_scheduled_vehicles(self):
        distribution = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.feeder if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        ContainerDwellTimeDistribution.update(
            distribution_name="uniform", average_number_of_hours=48,
            minimum_number_of_hours=0, maximum_number_of_hours=96, variance=100,
        ).where(
            (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.truck)
            & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.feeder)
        ).execute()
        for day in (5, 16):
            Schedule.create(
                vehicle_type=ModeOfTransport.feeder, service_name=f"Feeder {day}",
                vehicle_arrives_at=datetime.date(2025, 1, day), vehicle_arrives_at_time=datetime.time(12),
                average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
            )
        self.preview.hypothesize_with_mode_of_transport_distribution(distribution)
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            buffered = self.preview._get_throughput_over_time(
                "inbound", "day", datetime.date(2025, 1, 1), datetime.date(2025, 1, 15),
                include_prior_arrivals=True,
            )
        self.assertGreater(buffered[datetime.datetime(2025, 1, 14)], 0)
        self.assertLess(buffered[datetime.datetime(2025, 1, 14)], 100)

    def test_partial_slots_are_clipped_and_split_across_periods(self):
        distribution = {
            delivered: {
                picked_up: float(picked_up == (
                    ModeOfTransport.feeder if delivered == ModeOfTransport.truck else ModeOfTransport.truck
                ))
                for picked_up in ModeOfTransport
            }
            for delivered in ModeOfTransport
        }
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 6), vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
        )
        self.preview.hypothesize_with_mode_of_transport_distribution(distribution)
        slots = {
            datetime.datetime(2025, 1, 31, 23, 30): 0.5,
            datetime.datetime(2025, 2, 1, 12): 0.5,
        }
        start = datetime.datetime(2025, 1, 31, 23, 45)
        end = datetime.datetime(2025, 2, 1, 12, 30)
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview.get_expected_truck_arrival_slots",
            return_value=(slots, datetime.timedelta(hours=1)),
        ):
            for period, expected in (
                ("day", {datetime.datetime(2025, 1, 31): 12.5, datetime.datetime(2025, 2, 1): 50.0}),
                ("week", {datetime.datetime(2025, 1, 27): 62.5}),
                ("month", {datetime.datetime(2025, 1, 1): 12.5, datetime.datetime(2025, 2, 1): 50.0}),
            ):
                with self.subTest(period=period):
                    result = self.preview.get_throughput_over_time(
                        direction="outbound", period=period, start_time=start, end_time=end,
                    )
                    self.assertEqual(set(result), set(expected))
                    for timestamp, value in expected.items():
                        self.assertAlmostEqual(result[timestamp], value)

    def test_truck_pickup_storage_weights_follow_requested_unit(self):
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
                    StorageRequirement.empty if length == ContainerLength.twenty_feet else StorageRequirement.standard
                ))
                for requirement in StorageRequirement
            }
            for length in ContainerLength
        })
        for requirement, maximum in ((StorageRequirement.empty, 4), (StorageRequirement.standard, 8)):
            ContainerDwellTimeDistribution.update(
                distribution_name="uniform", average_number_of_hours=maximum / 2,
                minimum_number_of_hours=0, maximum_number_of_hours=maximum, variance=10,
            ).where(
                (ContainerDwellTimeDistribution.delivered_by == ModeOfTransport.feeder)
                & (ContainerDwellTimeDistribution.picked_up_by == ModeOfTransport.truck)
                & (ContainerDwellTimeDistribution.storage_requirement == requirement)
            ).execute()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 6), vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
        )
        self.preview.hypothesize_with_mode_of_transport_distribution(distribution)

        def slots(_anchor, dwell, _weekly, *, delivery):
            self.assertFalse(delivery)
            day = 7 if dwell.maximum == 4 else 8
            return {datetime.datetime(2025, 1, day): 1.0}, datetime.timedelta(hours=1)

        with mock.patch("conflowgen.previews.yard_throughput_preview.get_expected_truck_arrival_slots", side_effect=slots):
            teu = self.preview.get_throughput_over_time(direction="outbound", start_time=datetime.datetime(2025, 1, 7))
            containers = self.preview.get_throughput_over_time(
                direction="outbound", unit="containers", start_time=datetime.datetime(2025, 1, 7),
            )
        self.assertAlmostEqual(teu[datetime.datetime(2025, 1, 7)], 100 / 3)
        self.assertAlmostEqual(teu[datetime.datetime(2025, 1, 8)], 200 / 3)
        self.assertAlmostEqual(containers[datetime.datetime(2025, 1, 7)], 100 / 3)
        self.assertAlmostEqual(containers[datetime.datetime(2025, 1, 8)], 100 / 3)

        StorageRequirementDistributionRepository().set_distribution({
            length: {
                requirement: (
                    0.995 if length == ContainerLength.twenty_feet and requirement == StorageRequirement.empty
                    else float(length != ContainerLength.twenty_feet and requirement == StorageRequirement.standard)
                )
                for requirement in StorageRequirement
            }
            for length in ContainerLength
        })
        DataSummariesCache.reset_cache()
        with mock.patch("conflowgen.previews.yard_throughput_preview.get_expected_truck_arrival_slots", side_effect=slots):
            teu = self.preview.get_throughput_over_time(direction="outbound", start_time=datetime.datetime(2025, 1, 7))
        self.assertAlmostEqual(teu[datetime.datetime(2025, 1, 7)], 100 * 0.4975 / 1.4975)
        self.assertAlmostEqual(teu[datetime.datetime(2025, 1, 8)], 100 / 1.4975)

    def test_scheduled_move_on_time_bounds_is_included(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 6), vehicle_arrives_at_time=datetime.time(12),
            average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
        )
        arrival = datetime.datetime(2025, 1, 6, 12)
        result = self.preview.get_throughput_over_time(
            direction="inbound", start_time=arrival, end_time=arrival,
        )
        self.assertEqual(result, {datetime.datetime(2025, 1, 6): 100})

    def test_comparison_buffer_includes_departures_from_prior_arrivals(self):
        ContainerLengthDistributionRepository.set_distribution({
            ContainerLength.twenty_feet: 0.0, ContainerLength.forty_feet: 1.0,
            ContainerLength.forty_five_feet: 0.0, ContainerLength.other: 0.0,
        })
        DataSummariesCache.reset_cache()
        for arrival in (datetime.date(2024, 12, 28), datetime.date(2025, 1, 5)):
            Schedule.create(
                vehicle_type=ModeOfTransport.feeder,
                service_name=str(arrival),
                vehicle_arrives_at=arrival,
                vehicle_arrives_at_time=datetime.time(10),
                average_vehicle_capacity=100,
                average_inbound_container_volume=100,
                vehicle_arrives_every_k_days=-1,
            )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=120,
        ) as dwell, mock.patch(
            "conflowgen.comparisons.yard_throughput_comparison.YardThroughputAnalysis.get_throughput_over_time",
            return_value={datetime.datetime(2025, 1, 3): 0},
        ):
            result = YardThroughputComparison(self.preview, direction="outbound").get_comparison()

        self.assertEqual(result.preview.loc[datetime.datetime(2025, 1, 2)], 50)
        self.assertEqual(result.preview.loc[datetime.datetime(2025, 1, 10)], 50)
        self.assertTrue(all(call.args == (datetime.date(2025, 1, 1), datetime.date(2025, 1, 15))
                            for call in dwell.call_args_list))
        self.assertEqual((self.preview.start_date, self.preview.end_date),
                         (datetime.date(2025, 1, 1), datetime.date(2025, 1, 15)))

    def test_hourly_period_is_not_supported(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(period="hour")
        with self.assertRaises(ValueError):
            self.preview.get_average_throughput(period="hour")

    def test_single_schedule_daily(self):
        # One feeder arrival on day 1 with 100 TEU (= 100 boxes with 20-foot containers)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,  # 48 hours = 2 days
        ):
            result = self.preview.get_throughput_over_time()

        # Inbound on day 1, outbound on day 3 (48h later)
        self.assertEqual(
            {
                datetime.datetime(2025, 1, 1): 100.0,  # inbound
                datetime.datetime(2025, 1, 2): 0.0,
                datetime.datetime(2025, 1, 3): 100.0,  # outbound
            },
            result,
        )

    def test_updated_preview_configuration_is_not_cached(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            initial_result = self.preview.get_throughput_over_time(direction="inbound")
            self.assertEqual({datetime.datetime(2025, 1, 1): 100.0}, initial_result)

            self.preview.update(
                start_date=datetime.date(2025, 1, 2),
                end_date=datetime.date(2025, 1, 15),
                transportation_buffer=0.5,
            )
            updated_result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual({}, updated_result)

    def test_single_schedule_inbound_only(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual({datetime.datetime(2025, 1, 1): 100.0}, result)

    def test_single_schedule_outbound_only(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(direction="outbound")

        self.assertEqual({datetime.datetime(2025, 1, 3): 100.0}, result)

    def test_weekly_period(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),  # Wednesday
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(period="week")

        # Both moves are in the same week (week starting Monday 2024-12-30)
        self.assertEqual({datetime.datetime(2024, 12, 30): 200.0}, result)

    def test_monthly_period(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            result = self.preview.get_throughput_over_time(period="month")

        # Both moves are in January 2025
        self.assertEqual({datetime.datetime(2025, 1, 1): 200.0}, result)

    def test_multiple_schedules(self):
        # Feeder arrives day 1 with 100 TEU
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="FeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Train arrives day 2 with 50 TEU
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TrainService",
            vehicle_arrives_at=datetime.date(2025, 1, 2),
            vehicle_arrives_at_time=datetime.time(14, 0),
            average_vehicle_capacity=90,
            average_inbound_container_volume=50,
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,  # 24 hours = 1 day
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        self.assertEqual(
            {
                datetime.datetime(2025, 1, 1): 100.0,  # feeder inbound
                datetime.datetime(2025, 1, 2): 50.0,  # train inbound
            },
            result,
        )

    def test_recurring_schedule(self):
        # Feeder arrives every 7 days starting day 1
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="WeeklyFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            result = self.preview.get_throughput_over_time(direction="inbound")

        # Arrivals on Jan 1, Jan 8, and Jan 15 (within the 14-day scenario)
        expected = {datetime.datetime(2025, 1, 1) + datetime.timedelta(days=i): 0.0 for i in range(15)}
        expected[datetime.datetime(2025, 1, 1)] = 100.0
        expected[datetime.datetime(2025, 1, 8)] = 100.0
        expected[datetime.datetime(2025, 1, 15)] = 100.0
        self.assertEqual(expected, result)

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(direction="sideways")

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(period="year")

    def test_throughput_units_and_default(self):
        # Use 40-foot containers (2 TEU each) so TEU factor = 2.0
        ContainerLengthDistributionRepository.set_distribution(
            {
                ContainerLength.twenty_feet: 0.0,
                ContainerLength.forty_feet: 1.0,
                ContainerLength.forty_five_feet: 0.0,
                ContainerLength.other: 0.0,
            }
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,  # 100 TEU = 50 boxes (40-foot = 2 TEU each)
            vehicle_arrives_every_k_days=-1,
        )

        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            for direction, day in (("inbound", 1), ("outbound", 2)):
                expected_time = datetime.datetime(2025, 1, day)
                self.assertEqual(
                    {expected_time: 100.0}, self.preview.get_throughput_over_time(direction=direction)
                )
                self.assertEqual(
                    {expected_time: 50.0}, self.preview.get_throughput_over_time(direction=direction, unit="containers")
                )
                self.assertEqual(
                    {expected_time: 100.0}, self.preview.get_throughput_over_time(direction=direction, unit="teu")
                )
            weekly = self.preview.get_throughput_over_time(period="week", unit="containers")
            self.assertEqual({datetime.datetime(2024, 12, 30): 100.0}, weekly)

        self.assertAlmostEqual(100 / 14, self.preview.get_average_throughput())
        self.assertAlmostEqual(50 / 14, self.preview.get_average_throughput(unit="containers"))
        self.assertAlmostEqual(100 / 14, self.preview.get_average_throughput(unit="teu"))

    def test_invalid_unit_is_rejected_without_schedules(self):
        with self.assertRaises(ValueError):
            self.preview.get_throughput_over_time(unit="boxes")
        with self.assertRaises(ValueError):
            self.preview.get_average_throughput(unit="boxes")
        report = YardThroughputPreviewReport()
        with self.assertRaises(ValueError):
            report.get_report_as_text(unit="boxes")
        with self.assertRaises(ValueError):
            report.get_report_as_graph(unit="boxes")

    def test_report_uses_requested_unit_in_values_and_labels(self):
        ContainerLengthDistributionRepository.set_distribution({
            ContainerLength.twenty_feet: 0.0, ContainerLength.forty_feet: 1.0,
            ContainerLength.forty_five_feet: 0.0, ContainerLength.other: 0.0,
        })
        DataSummariesCache.reset_cache()
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder, service_name="Feeder",
            vehicle_arrives_at=datetime.date(2025, 1, 1), vehicle_arrives_at_time=datetime.time(10),
            average_vehicle_capacity=300, average_inbound_container_volume=100, vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            for unit, expected, label in (("teu", 100, "TEU"), ("containers", 50, "containers")):
                with self.subTest(unit=unit):
                    kwargs = {"direction": "inbound", "unit": unit}
                    text = report.get_report_as_text(**kwargs)
                    ax = report.get_report_as_graph(**kwargs)
                    self.assertIn(f"reported in {label}", text)
                    self.assertIn(f"{expected:.1f}", text)
                    self.assertEqual([expected], list(ax.lines[0].get_ydata()))
                    self.assertIn(label, ax.get_ylabel())
            self.assertIn("reported in TEU", report.get_report_as_text(direction="inbound"))
            self.assertEqual([100], list(report.get_report_as_graph(direction="inbound").lines[0].get_ydata()))

    def test_report_as_text(self):
        report = YardThroughputPreviewReport().get_report_as_text()
        self.assertIn("maximum daily yard throughput", report)
        self.assertIn("average daily yard throughput", report)

    def test_report_as_text_weekly(self):
        report = YardThroughputPreviewReport().get_report_as_text(period="week")
        self.assertIn("maximum weekly yard throughput", report)
        self.assertIn("average weekly yard throughput", report)

    def test_report_as_text_monthly(self):
        report = YardThroughputPreviewReport().get_report_as_text(period="month")
        self.assertIn("maximum monthly yard throughput", report)
        self.assertIn("average monthly yard throughput", report)

    def test_report_as_graph_no_data(self):
        report = YardThroughputPreviewReport()
        ax = report.get_report_as_graph()
        self.assertEqual(len(ax.lines), 0)
        self.assertTrue(any(text.get_text() == "No data" for text in ax.texts))

    def test_report_as_graph_with_data(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph()
            self.assertEqual("Preview of yard throughput", ax.get_title())
            self.assertGreater(len(ax.lines), 0)

    def test_report_as_graph_direction_inbound(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(direction="inbound")
            self.assertIn("(inbound)", ax.get_title())

    def test_report_as_graph_direction_outbound(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(direction="outbound")
            self.assertIn("(outbound)", ax.get_title())

    def test_report_as_graph_with_figsize(self):
        """figsize kwarg must be consumed, not passed through to the assert."""
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=24,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph(figsize=(10, 5))
            self.assertIsNotNone(ax)
            # Verify the figure has the requested size
            width, height = ax.figure.get_size_inches()
            self.assertAlmostEqual(10, width)
            self.assertAlmostEqual(5, height)

    def test_get_average_throughput_no_schedules(self):
        self.assertEqual(0.0, self.preview.get_average_throughput())

    def test_get_average_throughput_daily(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # One arrival on day 1 with 100 TEU (= 100 boxes with 20-foot containers)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / 14 days = 7.14... boxes/day
        self.assertAlmostEqual(100.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_weekly(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days = 2 weeks
        # One arrival on day 1 with 100 TEU (= 100 boxes)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / 2 weeks = 50 boxes/week
        self.assertAlmostEqual(50.0, self.preview.get_average_throughput(period="week"))

    def test_get_average_throughput_monthly(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # One arrival on day 1 with 100 TEU (= 100 boxes)
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 100 boxes / (14/30.44) months ≈ 217.4 boxes/month
        expected = 100.0 / (14 / 30.44)
        self.assertAlmostEqual(expected, self.preview.get_average_throughput(period="month"))

    def test_get_average_throughput_multiple_arrivals(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # Arrival 1: day 1, 100 TEU
        # Arrival 2: day 8, 50 TEU
        # Total: 150 TEU = 150 boxes
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="FeederService1",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name="TrainService1",
            vehicle_arrives_at=datetime.date(2025, 1, 8),
            vehicle_arrives_at_time=datetime.time(14, 0),
            average_vehicle_capacity=90,
            average_inbound_container_volume=50,
            vehicle_arrives_every_k_days=-1,
        )
        # Average = 150 boxes / 14 days = 10.71... boxes/day
        self.assertAlmostEqual(150.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_recurring_schedule(self):
        # Scenario: 2025-01-01 to 2025-01-15 = 14 days
        # Feeder arrives every 7 days starting day 1: Jan 1, Jan 8, Jan 15 = 3 arrivals
        # Each brings 100 TEU = 100 boxes
        # Total: 300 boxes
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="WeeklyFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=7,
        )
        # Average = 300 boxes / 14 days = 21.43... boxes/day
        self.assertAlmostEqual(300.0 / 14, self.preview.get_average_throughput(period="day"))

    def test_get_average_throughput_invalid_period(self):
        with self.assertRaises(ValueError):
            self.preview.get_average_throughput(period="year")

    def test_report_as_graph_has_average_line(self):
        Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=datetime.date(2025, 1, 1),
            vehicle_arrives_at_time=datetime.time(10, 0),
            average_vehicle_capacity=300,
            average_inbound_container_volume=100,
            vehicle_arrives_every_k_days=-1,
        )
        with mock.patch(
            "conflowgen.previews.yard_throughput_preview."
            "ContainerDwellTimeDistributionManager.get_average_container_dwell_time",
            return_value=48,
        ):
            report = YardThroughputPreviewReport()
            ax = report.get_report_as_graph()
            self.assertEqual(2, len(ax.lines))
            self.assertEqual([100, 0, 100], list(ax.lines[0].get_ydata()))
            self.assertEqual("Estimated", ax.lines[0].get_label())
            self.assertAlmostEqual(200 / 3, ax.lines[1].get_ydata()[0])
            self.assertIn("66.7", report.get_report_as_text())
            self.assertEqual("Average (66.7 TEU)", ax.lines[1].get_label())

            inbound_ax = report.get_report_as_graph(direction="inbound")
            self.assertEqual(100, inbound_ax.lines[1].get_ydata()[0])
