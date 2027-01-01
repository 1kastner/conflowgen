import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from conflowgen.application.repositories.table_modification_repository import (
    TableModificationRepository,
)
from conflowgen.comparisons import (
    AbstractTimeSeriesComparison,
    QuaySideThroughputComparison,
    RailGateThroughputComparison,
    TruckGateThroughputComparison,
    YardCapacityComparison,
    YardThroughputComparison,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.distribution_models.container_length_distribution import (
    ContainerLengthDistribution,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestComparisonFreshness(unittest.TestCase):
    def setUp(self):
        database = setup_sqlite_in_memory_db()
        self.addCleanup(database_proxy.initialize, None)
        self.addCleanup(database.close)
        create_tables(database)
        ContainerLengthDistribution.create(container_length=ContainerLength.twenty_feet, fraction=1.0)
        self.day = datetime.datetime(2025, 1, 6)

    @staticmethod
    def _record_successful_generation():
        revisions = TableModificationRepository.begin_generation()
        TableModificationRepository.finish_generation(revisions)

    def _run_comparison(self, comparison_class):
        preview = SimpleNamespace(
            start_date=self.day.date(),
            end_date=self.day.date(),
            get_throughput_over_time=lambda **kwargs: {self.day: 10.0},
            _get_throughput_over_time=lambda **kwargs: {self.day: 10.0},
            get_daily_teu_over_time=lambda: {self.day.date(): SimpleNamespace(inbound=6.0, outbound=4.0)},
            get_truck_arrivals_over_time=lambda **kwargs: {self.day: 10.0},
            get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(teu={self.day: 10.0}),
            _get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(teu={self.day: 10.0}),
        )
        analysis = SimpleNamespace(
            get_used_yard_capacity_over_time=lambda **kwargs: SimpleNamespace(teu={self.day: 12.0})
        )
        with (
            patch(
                "conflowgen.analyses.quay_side_throughput_analysis.QuaySideThroughputAnalysis.get_throughput_over_time",
                return_value={self.day: 12.0},
            ),
            patch(
                "conflowgen.analyses.rail_gate_throughput_analysis.RailGateThroughputAnalysis.get_throughput_over_time",
                return_value={self.day: 12.0},
            ),
            patch(
                "conflowgen.analyses.truck_gate_throughput_analysis.TruckGateThroughputAnalysis.get_throughput_over_time",
                return_value={self.day: 12.0},
            ),
            patch(
                "conflowgen.analyses.yard_throughput_analysis.YardThroughputAnalysis.get_throughput_over_time",
                return_value={self.day: 6.0},
            ),
        ):
            if comparison_class is YardCapacityComparison:
                return comparison_class(preview, analysis).get_comparison()
            return comparison_class(preview).get_comparison()

    def test_all_database_comparisons_warn_and_continue_when_inputs_changed(self):
        self._record_successful_generation()
        ContainerLengthDistribution.update(fraction=0.5).execute()

        for comparison_class in (
            QuaySideThroughputComparison,
            RailGateThroughputComparison,
            TruckGateThroughputComparison,
            YardCapacityComparison,
            YardThroughputComparison,
        ):
            with self.subTest(comparison=comparison_class.__name__):
                with self.assertLogs("conflowgen", level="WARNING") as logs:
                    data = self._run_comparison(comparison_class)
                self.assertEqual(len(logs.output), 1)
                self.assertIn("out of date", logs.output[0])
                self.assertIn("containerlengthdistribution", logs.output[0])
                self.assertEqual(data.difference.loc[self.day], 2.0)

    def test_current_inputs_do_not_warn(self):
        self._record_successful_generation()
        with self.assertNoLogs("conflowgen", level="WARNING"):
            data = self._run_comparison(QuaySideThroughputComparison)
        self.assertEqual(data.difference.loc[self.day], 2.0)

    def test_unknown_freshness_warns_and_continues(self):
        with self.assertLogs("conflowgen", level="WARNING") as logs:
            data = self._run_comparison(QuaySideThroughputComparison)
        self.assertIn("no successful tracked generation", logs.output[0])
        self.assertEqual(data.difference.loc[self.day], 2.0)

    def test_explicit_mappings_do_not_check_database_freshness(self):
        with self.assertNoLogs("conflowgen", level="WARNING"):
            data = AbstractTimeSeriesComparison({self.day: 10}, {self.day: 12}).get_comparison()
        self.assertEqual(data.difference.loc[self.day], 2.0)
