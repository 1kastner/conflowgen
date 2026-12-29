import datetime
import unittest

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
from conflowgen.domain_models.large_vehicle_schedule import Schedule
from conflowgen.previews.yard_capacity_preview_report import (
    YardCapacityPreviewReport,
)
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestYardCapacityPreviewReport(UnitTestCaseWithMatplotlib):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        create_tables(self.sqlite_db)
        seed_all_distributions()
        now = datetime.datetime.now()
        ContainerFlowGenerationProperties.create(
            start_date=now.date(),
            end_date=(now + datetime.timedelta(weeks=2)).date(),
        )
        self.report = YardCapacityPreviewReport()

    def test_no_data_as_text(self):
        report = self.report.get_report_as_text()
        self.assertIn("maximum used yard capacity:", report)

    def test_no_data_as_graph(self):
        axes = self.report.get_report_as_graph()
        self.assertIsNotNone(axes)
