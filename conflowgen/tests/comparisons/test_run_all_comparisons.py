import datetime
import logging
from unittest import mock

import conflowgen
from conflowgen.comparisons import reports, run_all_comparisons
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestRunAllComparisons(UnitTestCaseWithMatplotlib):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        seed_all_distributions()
        self.start_date = datetime.date(2025, 1, 6)
        self.manager = conflowgen.ContainerFlowGenerationManager()
        self.manager.set_properties(
            name="Comparison test",
            start_date=self.start_date,
            end_date=self.start_date + datetime.timedelta(days=7),
        )

    def tearDown(self):
        self.sqlite_db.close()
        database_proxy.initialize(None)
        conflowgen.DataSummariesCache.reset_cache()
        super().tearDown()

    def test_default_text_output(self):
        self.assertIs(conflowgen.run_all_comparisons, run_all_comparisons)
        with self.assertLogs("conflowgen", level="INFO") as context:
            run_all_comparisons()
        info = [record.getMessage() for record in context.records if record.levelno == logging.INFO]
        warnings = [record.getMessage() for record in context.records if record.levelno == logging.WARNING]
        self.assertEqual(len(info), 3 * len(list(reports)) + 2)
        self.assertIn("Quay Side Throughput Comparison Report", info[1])
        self.assertEqual(info[-1], "All comparisons have been presented.")
        self.assertEqual(len(warnings), len(list(reports)))
        self.assertTrue(all("no successful tracked generation" in message for message in warnings))

    @mock.patch("matplotlib.pyplot.show")
    def test_graph_only_output(self, show):
        display_text = mock.Mock()
        run_all_comparisons(as_text=False, as_graph=True, display_text_func=display_text)
        self.assertEqual(show.call_count, len(list(reports)))
        self.assertEqual(display_text.call_count, 2 * len(list(reports)) + 2)

    @mock.patch("matplotlib.pyplot.show")
    def test_text_and_graphs_after_generation(self, show):
        conflowgen.PortCallManager().add_service_that_calls_terminal(
            vehicle_type=conflowgen.ModeOfTransport.feeder,
            service_name="Comparison test service",
            vehicle_arrives_at=self.start_date,
            vehicle_arrives_at_time=datetime.time(6),
            average_vehicle_capacity=100,
            average_inbound_container_volume=20,
            vehicle_arrives_every_k_days=7,
        )
        self.manager.generate(seed=42)
        container_count = Container.select().count()
        self.assertGreater(container_count, 0)
        output = []
        run_all_comparisons(
            as_text=True,
            as_graph=True,
            display_text_func=output.append,
            display_in_markup_language="markdown",
            static_graphs=True,
            display_as_ipython_svg=True,
        )
        self.assertEqual(show.call_count, len(list(reports)))
        self.assertEqual(len(output), 3 * len(list(reports)) + 2)
        self.assertIn("#### Quay Side Throughput Comparison Report", output[1])
        self.assertTrue(any("mean signed difference" in text for text in output))
        self.assertEqual(Container.select().count(), container_count)

    def test_requires_output_mode(self):
        with self.assertRaises(AssertionError):
            run_all_comparisons(as_text=False, as_graph=False)
