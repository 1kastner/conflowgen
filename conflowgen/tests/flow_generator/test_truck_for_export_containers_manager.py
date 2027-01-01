from __future__ import annotations

import datetime
import math
import random
import unittest
import unittest.mock
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np

from conflowgen.api.container_dwell_time_distribution_manager import (
    ContainerDwellTimeDistributionManager,
)
from conflowgen.application.models.random_seed_store import RandomSeedStore
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
)
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_models.container_dwell_time_distribution import (
    ContainerDwellTimeDistribution,
)
from conflowgen.domain_models.distribution_models.truck_arrival_distribution import (
    TruckArrivalDistribution,
)
from conflowgen.domain_models.distribution_repositories.container_dwell_time_distribution_repository import (
    ContainerDwellTimeDistributionRepository,
)
from conflowgen.domain_models.distribution_seeders import (
    container_dwell_time_distribution_seeder,
    truck_arrival_distribution_seeder,
)
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import LargeScheduledVehicle, Truck
from conflowgen.flow_generator.truck_for_export_containers_manager import (
    TruckForExportContainersManager,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db
from conflowgen.tools.continuous_distribution import ContinuousDistribution, Uniform
from conflowgen.tools.truck_arrival_probabilities import (
    get_expected_truck_arrival_slots,
)
from conflowgen.tools.weekly_distribution import WeeklyDistribution


class TestTruckForExportContainersManager(unittest.TestCase):
    def setUp(self) -> None:
        """Create container database in memory"""
        sqlite_db = setup_sqlite_in_memory_db()
        sqlite_db.create_tables(
            [
                TruckArrivalDistribution,
                ContainerDwellTimeDistribution,
                Container,
                Destination,
                Truck,
                LargeScheduledVehicle,
                Schedule,
                TruckArrivalInformationForDelivery,
                RandomSeedStore,
            ]
        )
        truck_arrival_distribution_seeder.seed()
        container_dwell_time_distribution_seeder.seed()

        container_dwell_time_distributions = (
            ContainerDwellTimeDistributionRepository.get_distributions()
        )
        self.container_dwell_time_distributions_from_truck_to = (
            container_dwell_time_distributions[ModeOfTransport.truck]
        )

        # Enables visualisation, helpful for probability distributions.
        # However, this blocks the execution of tests.
        self.visual_debug = False

        self.manager = TruckForExportContainersManager()
        self.manager.reload_distributions()

    def test_seeded_delivery_times_and_random_state(self):
        pairs = [(hour, float(hour % 7 != 0)) for hour in range(168)]
        weekly = WeeklyDistribution(pairs, 9)
        self.manager.seeded_random = random.Random(12345)
        self.manager.time_window_length_in_hours = 1.0
        anchor = datetime.datetime(2025, 1, 6, 12, 15, 23, 456789)
        with unittest.mock.patch.object(
            self.manager, "_get_distributions", return_value=(Uniform(2, 10), weekly)
        ), unittest.mock.patch.object(
            self.manager.seeded_random, "choices", wraps=self.manager.seeded_random.choices,
        ) as choices:
            times = [self.manager._get_container_delivery_time(Container(), anchor) for _ in range(5)]

        self.assertEqual(times, [
            datetime.datetime(2025, 1, 6, 5, 0, 35, 998860),
            datetime.datetime(2025, 1, 6, 8, 17, 37, 185087),
            datetime.datetime(2025, 1, 6, 5, 11, 25, 561176),
            datetime.datetime(2025, 1, 6, 6, 9, 32, 374897),
            datetime.datetime(2025, 1, 6, 3, 25, 32, 594389),
        ])
        self.assertEqual(self.manager.seeded_random.random(), 0.5620784880758429)
        state = self.manager.seeded_random.getstate()
        expected, _duration = get_expected_truck_arrival_slots(anchor, Uniform(2, 10), dict(pairs), delivery=True)
        self.assertEqual(self.manager.seeded_random.getstate(), state)
        selected = choices.call_args_list[0].kwargs
        first = anchor.replace(minute=0, second=0, microsecond=0) - datetime.timedelta(hours=9)
        generator_slots = {
            first + datetime.timedelta(hours=offset): probability
            for offset, probability in zip(selected["population"], selected["weights"]) if probability > 0
        }
        self.assertEqual(expected, generator_slots)

    def visualize_probabilities(
        self, container: Container, drawn_times, container_departure_time
    ):
        import inspect  # pylint: disable=import-outside-toplevel

        import seaborn as sns  # pylint: disable=import-outside-toplevel

        container_dwell_time_distribution, _ = self._get_distributions(container)
        sns.kdeplot(drawn_times, bw=0.01).set(
            title="Triggered from: " + inspect.stack()[1].function
        )
        plt.axvline(x=container_departure_time, color="k")
        plt.axvline(
            x=container_departure_time
            - datetime.timedelta(hours=container_dwell_time_distribution.minimum)
        )
        plt.axvline(
            x=container_departure_time
            - datetime.timedelta(hours=container_dwell_time_distribution.maximum)
        )

        x = np.linspace(
            0,
            int(container_dwell_time_distribution.maximum),
            int(container_dwell_time_distribution.maximum),
        )

        x_in_range = x[
            np.where(
                (container_dwell_time_distribution.minimum < x)
                & (x < container_dwell_time_distribution.maximum)
            )
        ]
        ax2 = plt.gca().twinx()
        probs = container_dwell_time_distribution.get_probabilities(x_in_range)

        ax2.plot(
            [
                container_departure_time - datetime.timedelta(hours=h)
                for h in x_in_range
            ],
            probs,
            color="gray",
            lw=5,
            alpha=0.9,
        )

        plt.show(block=True)

    def _get_distributions(
        self, container: Container
    ) -> tuple[ContinuousDistribution, WeeklyDistribution | None]:

        # pylint: disable=protected-access
        container_dwell_time_distribution, truck_arrival_distribution = (
            self.manager._get_distributions(container)
        )

        return container_dwell_time_distribution, truck_arrival_distribution

    def test_delivery_time_in_required_time_range_weekday(self):

        container_departure_time = datetime.datetime(
            year=2021, month=7, day=30, hour=11, minute=55
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )
        dwell_time_distribution = self.container_dwell_time_distributions_from_truck_to[
            ModeOfTransport.deep_sea_vessel
        ]
        dwell_time_distribution_for_standard_container = dwell_time_distribution[
            StorageRequirement.standard
        ]
        minimum_dwell_time = dwell_time_distribution_for_standard_container.minimum
        maximum_dwell_time = dwell_time_distribution_for_standard_container.maximum
        delivery_times = []
        for i in range(1000):
            # pylint: disable=protected-access
            delivery_time = self.manager._get_container_delivery_time(
                container, container_departure_time
            )

            self.assertLessEqual(
                delivery_time,
                container_departure_time,
                "container must not arrive later than their departure time "
                f"but here we had {delivery_time} in round {i + 1}",
            )
            self.assertTrue(
                delivery_time.weekday() != 6,
                f"containers do not arrive on Sundays, but here we had {delivery_time} in round {i + 1}",
            )
            delivery_times.append(delivery_time)

            dwell_time = (
                container_departure_time - delivery_time
            ).total_seconds() / 3600
            self.assertGreaterEqual(dwell_time, minimum_dwell_time)
            self.assertLessEqual(dwell_time, maximum_dwell_time)

        if self.visual_debug:
            self.visualize_probabilities(
                container, delivery_times, container_departure_time
            )

    def test_delivery_time_in_required_time_range_with_sunday(self):
        container_departure_time = datetime.datetime(
            year=2021,
            month=8,
            day=2,
            hour=11,
            minute=30,  # 11:30 -3h dwell time = 08:30 latest arrival
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )
        dwell_time_distribution = self.container_dwell_time_distributions_from_truck_to[
            ModeOfTransport.deep_sea_vessel
        ]
        dwell_time_distribution_for_standard_container = dwell_time_distribution[
            StorageRequirement.standard
        ]
        minimum_dwell_time = dwell_time_distribution_for_standard_container.minimum
        maximum_dwell_time = dwell_time_distribution_for_standard_container.maximum

        delivery_times = []
        for i in range(1000):
            # pylint: disable=protected-access
            delivery_time = self.manager._get_container_delivery_time(
                container, container_departure_time
            )

            delivery_times.append(delivery_time)
            self.assertLessEqual(
                delivery_time,
                container_departure_time,
                "container must not arrive later than their departure time "
                f"but here we had {delivery_time} in round {i + 1}",
            )
            self.assertTrue(
                delivery_time.weekday() != 6,
                f"containers do not arrive on Sundays, but here we had {delivery_time} in round {i + 1}",
            )

            dwell_time = (
                container_departure_time - delivery_time
            ).total_seconds() / 3600
            self.assertGreaterEqual(dwell_time, minimum_dwell_time)
            self.assertLessEqual(dwell_time, maximum_dwell_time)

        if self.visual_debug:
            self.visualize_probabilities(
                container, delivery_times, container_departure_time
            )

        weekday_counter = Counter(
            [delivery_time.weekday() for delivery_time in delivery_times]
        )
        self.assertIn(
            4,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Friday must be counted (30.07.2021)",
        )
        self.assertIn(
            5,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Saturday must be counted (31.07.2021)",
        )
        self.assertIn(
            0,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Monday must be counted (02.08.2021)",
        )

    def test_delivery_time_in_required_time_range_with_sunday_and_at_different_day_times(
        self,
    ):
        container_departure_time = datetime.datetime(
            year=2021, month=8, day=2, hour=11, minute=2
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )

        dwell_time_distribution = self.container_dwell_time_distributions_from_truck_to[
            ModeOfTransport.deep_sea_vessel
        ]
        dwell_time_distribution_for_standard_container = dwell_time_distribution[
            StorageRequirement.standard
        ]
        minimum_dwell_time = dwell_time_distribution_for_standard_container.minimum
        maximum_dwell_time = dwell_time_distribution_for_standard_container.maximum

        delivery_times = []
        for i in range(1000):
            # pylint: disable=protected-access
            delivery_time = self.manager._get_container_delivery_time(
                container, container_departure_time
            )

            dwell_time = (
                container_departure_time - delivery_time
            ).total_seconds() / 3600
            self.assertGreaterEqual(dwell_time, minimum_dwell_time)
            self.assertLessEqual(dwell_time, maximum_dwell_time)

            delivery_times.append(delivery_time)
            self.assertLessEqual(
                delivery_time,
                container_departure_time,
                "container must not arrive later than their departure time "
                f"but here we had {delivery_time} in round {i + 1}",
            )
            self.assertNotEqual(
                delivery_time.weekday(),
                6,
                f"containers do not arrive on Sundays, "
                f"but here we had {delivery_time} in round {i + 1}",
            )

        if self.visual_debug:
            self.visualize_probabilities(
                container, delivery_times, container_departure_time
            )

        weekday_counter = Counter(
            [delivery_time.weekday() for delivery_time in delivery_times]
        )
        self.assertIn(
            4,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Friday must be counted (30.07.2021)",
        )
        self.assertIn(
            5,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Saturday must be counted (31.07.2021)",
        )
        self.assertIn(
            0,
            weekday_counter.keys(),
            "Probability (out of 1000 repetitions): "
            "At least once a Monday must be counted (02.08.2021)",
        )

    def test_distributions_match(self):
        truck_arrival_distribution = self.manager.truck_arrival_distributions[
            ModeOfTransport.feeder
        ][StorageRequirement.standard]
        dwell_time_distribution = self.container_dwell_time_distributions_from_truck_to[
            ModeOfTransport.feeder
        ][StorageRequirement.standard]
        self.assertEqual(
            truck_arrival_distribution.size_of_time_window_in_hours,
            math.floor(dwell_time_distribution.maximum) - 1,
        )

    def test_nothing_to_do(self):
        with unittest.mock.patch.object(
            self.manager.vehicle_factory, "create_truck", return_value=None
        ) as create_truck_method:
            self.manager.generate_trucks_for_delivering()

        create_truck_method.assert_not_called()

    def test_happy_path(self):
        container_arrival_time = datetime.datetime(year=2022, month=8, day=10)
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.deep_sea_vessel,
            service_name="TestDeepSeaService",
            vehicle_arrives_at=container_arrival_time.date(),
            vehicle_arrives_at_time=container_arrival_time.time(),
            average_vehicle_capacity=5000,
            average_inbound_container_volume=1200,
        )
        lsv = LargeScheduledVehicle.create(
            vehicle_name="TestDeepSeaVessel",
            capacity_in_teu=schedule.average_vehicle_capacity,
            inbound_container_volume=schedule.average_inbound_container_volume,
            scheduled_arrival=container_arrival_time,
            schedule=schedule,
        )

        self._use_uniform_distribution()

        for _ in range(1000):
            Container.create(
                delivered_by=ModeOfTransport.truck,
                picked_up_by=ModeOfTransport.deep_sea_vessel,
                picked_up_by_large_scheduled_vehicle=lsv,
                picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
                storage_requirement=StorageRequirement.standard,
                weight=random.randint(2, 30),
                length=ContainerLength.twenty_feet,
            )

        with unittest.mock.patch.object(
            self.manager.vehicle_factory, "create_truck", return_value=None
        ) as create_truck_method:
            self.manager.generate_trucks_for_delivering()

        self.assertEqual(create_truck_method.call_count, 1000)

    @staticmethod
    def _use_uniform_distribution():
        container_dwell_time_distribution_manager = (
            ContainerDwellTimeDistributionManager()
        )
        container_dwell_time_distributions = container_dwell_time_distribution_manager.get_container_dwell_time_distribution()
        new_distribution = {}
        for inbound_vehicle in ModeOfTransport:
            new_distribution[inbound_vehicle] = {}
            for outbound_vehicle in ModeOfTransport:
                new_distribution[inbound_vehicle][outbound_vehicle] = {}
                for storage_requirement in StorageRequirement:
                    distribution = container_dwell_time_distributions[inbound_vehicle][
                        outbound_vehicle
                    ][storage_requirement]
                    distribution_dict = distribution.to_dict()
                    distribution_dict["distribution_name"] = "uniform"
                    new_distribution[inbound_vehicle][outbound_vehicle][
                        storage_requirement
                    ] = distribution_dict
        container_dwell_time_distribution_manager.set_container_dwell_time_distribution(
            new_distribution
        )

    def test_delivery_time_minimum(self):
        container_departure_time = datetime.datetime(
            year=2021,
            month=8,
            day=6,
            hour=12,
            minute=19,  # a Monday
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )

        # For the minimal dwell time, the maximum values need to be drawn
        # pylint: disable=protected-access
        delivery_time = self.manager._get_container_delivery_time(
            container,
            container_departure_time,
            _debug_check_distribution_property="maximum",
        )

        distribution = self.manager.container_dwell_time_distributions[
            ModeOfTransport.truck
        ][ModeOfTransport.deep_sea_vessel][StorageRequirement.standard]
        self.assertEqual(12, distribution.minimum)

        minimum = datetime.datetime(2021, 8, 5, 22, 59)
        self.assertEqual(minimum, delivery_time)

        # export container -
        container_dwell_time = (
            container_departure_time - minimum
        ).total_seconds() / 3600
        self.assertGreater(distribution.maximum, container_dwell_time)
        self.assertLess(distribution.minimum, container_dwell_time)

    def test_delivery_time_minimum_at_hour_boundary(self):
        container_departure_time = datetime.datetime(
            year=2021, month=8, day=6, hour=12
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )

        # pylint: disable=protected-access
        delivery_time = self.manager._get_container_delivery_time(
            container,
            container_departure_time,
            _debug_check_distribution_property="maximum",
        )

        distribution = self.manager.container_dwell_time_distributions[
            ModeOfTransport.truck
        ][ModeOfTransport.deep_sea_vessel][StorageRequirement.standard]
        dwell_time = (container_departure_time - delivery_time).total_seconds() / 3600
        self.assertGreaterEqual(dwell_time, distribution.minimum)
        self.assertLessEqual(dwell_time, distribution.maximum)

    def test_delivery_time_excludes_slots_past_cutoff(self):
        container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.feeder,
            picked_up_by_initial=ModeOfTransport.feeder,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )
        distribution = self.manager.container_dwell_time_distributions[
            ModeOfTransport.truck
        ][ModeOfTransport.feeder][StorageRequirement.standard]
        self.assertEqual(distribution.maximum, 257)

        with unittest.mock.patch.object(
            distribution,
            "get_probabilities",
            side_effect=lambda xs, reversed_distribution: np.ones(len(xs)),
        ):
            for slot_length in (0.5, 1, 2):
                arrivals = WeeklyDistribution(
                    [(i * slot_length, 1) for i in range(int(168 / slot_length))],
                    size_of_time_window_in_hours=256,
                )
                self.manager.time_window_length_in_hours = slot_length
                with unittest.mock.patch.object(
                    self.manager, "_get_distributions", return_value=(distribution, arrivals)
                ):
                    for minute in (0, 30, 59):
                        with self.subTest(slot_length=slot_length, minute=minute):
                            departure = datetime.datetime(2021, 8, 6, 12, minute)
                            # pylint: disable=protected-access
                            delivery = self.manager._get_container_delivery_time(
                                container, departure, _debug_check_distribution_property="maximum"
                            )
                            dwell_time = (departure - delivery).total_seconds() / 3600
                            self.assertGreaterEqual(dwell_time, distribution.minimum)
                            self.assertLessEqual(dwell_time, distribution.maximum)

    def test_delivery_time_maximum(self):
        container_departure_time = datetime.datetime(
            year=2021,
            month=8,
            day=8,
            hour=12,
            minute=13,  # a Monday
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )

        # For maximum dwell time, minimal values need to be drawn
        # pylint: disable=protected-access
        delivery_time = self.manager._get_container_delivery_time(
            container,
            container_departure_time,
            _debug_check_distribution_property="minimum",
        )

        distribution_1 = self.manager.container_dwell_time_distributions[
            ModeOfTransport.truck
        ][ModeOfTransport.deep_sea_vessel][StorageRequirement.standard]
        self.assertEqual(468, distribution_1.maximum)

        distribution_2 = self.manager.truck_arrival_distributions[
            ModeOfTransport.deep_sea_vessel
        ][StorageRequirement.standard]
        distribution_2_maximum = distribution_2.size_of_time_window_in_hours
        self.assertEqual(467, distribution_2_maximum)

        maximum = datetime.datetime(2021, 8, 8, 12) - datetime.timedelta(hours=467)
        self.assertEqual(maximum, delivery_time)

        container_dwell_time = (
            container_departure_time - maximum
        ).total_seconds() / 3600
        self.assertGreater(distribution_1.maximum, container_dwell_time)
        self.assertLess(distribution_1.minimum, container_dwell_time)

    def test_delivery_time_average(self):
        container_departure_time = datetime.datetime(
            year=2021,
            month=8,
            day=8,
            hour=12,
            minute=13,  # a Monday
        )
        container: Container = Container.create(
            delivered_by=ModeOfTransport.truck,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            storage_requirement=StorageRequirement.standard,
            weight=23,
            length=ContainerLength.twenty_feet,
        )

        # pylint: disable=protected-access
        delivery_time = self.manager._get_container_delivery_time(
            container,
            container_departure_time,
            _debug_check_distribution_property="average",
        )

        distribution = self.manager.container_dwell_time_distributions[
            ModeOfTransport.truck
        ][ModeOfTransport.deep_sea_vessel][StorageRequirement.standard]
        self.assertEqual(156, distribution.average)
        self.assertEqual(468, distribution.maximum)

        # the distribution is inverted and the random_time_component is set to zero. Actually, the value can rise close
        # to one, meaning that the last `-1` would be much smaller.
        average = datetime.datetime(2021, 8, 8, 12) - datetime.timedelta(
            hours=(468 - 156 - 1)
        )
        self.assertEqual(average, delivery_time)

        container_dwell_time = (
            container_departure_time - average
        ).total_seconds() / 3600
        self.assertGreater(distribution.maximum, container_dwell_time)
        self.assertLess(distribution.minimum, container_dwell_time)
