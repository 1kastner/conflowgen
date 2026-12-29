import datetime
from unittest import mock

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.database_connection.create_tables import create_tables
from conflowgen.descriptive_datatypes import UsedYardCapacityOverTime
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.distribution_seeders import seed_all_distributions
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
        self.assertEqual(len(axes.figure.axes), 2)
        average_ax = axes.figure.axes[1]
        self.assertEqual(average_ax.patches[0].get_width(), 0)
        self.assertTrue(any(text.get_text() == "No data" for text in axes.texts))

    def test_graph_shows_average_as_separate_horizontal_bar(self):
        time = datetime.datetime(2025, 1, 1)
        hourly = UsedYardCapacityOverTime(teu={time: 100.0}, containers={time: 50})
        with mock.patch.object(
            self.report.preview, "get_used_yard_capacity_over_time", return_value=hourly
        ) as hourly_preview, mock.patch.object(
            self.report.preview, "get_average_used_yard_capacity", return_value=42.5
        ) as average_preview:
            ax = self.report.get_report_as_graph(storage_requirement=StorageRequirement.standard)

        hourly_preview.assert_called_once_with(storage_requirement=StorageRequirement.standard)
        average_preview.assert_called_once_with()
        self.assertEqual(list(ax.lines[0].get_ydata()), [100.0])
        average_ax = ax.figure.axes[1]
        self.assertEqual(average_ax.patches[0].get_width(), 42.5)
        self.assertEqual(average_ax.get_xlabel(), "Estimated average yard capacity (TEU)")
        self.assertEqual(average_ax.get_yticklabels()[0].get_text(), "All storage requirements")
