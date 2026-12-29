import datetime
from unittest import mock

from conflowgen.analyses.container_flow_by_vehicle_instance_analysis_report import (
    ContainerFlowByVehicleInstanceAnalysisReport,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestContainerFlowByVehicleInstanceAnalysisReport(UnitTestCaseWithMatplotlib):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.addCleanup(self.sqlite_db.close)
        self.sqlite_db.create_tables([ContainerFlowGenerationProperties])
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2025, 1, 1),
            end_date=datetime.datetime(2025, 1, 31),
        )

    def test_plot_contains_unconnected_points_only(self):
        report = ContainerFlowByVehicleInstanceAnalysisReport()
        vehicle_identifier = mock.Mock(
            id=1,
            vehicle_name="TestFeeder1",
            service_name="TestFeederService",
            vehicle_arrival_time=datetime.datetime(2025, 1, 15, 12),
        )
        plain_table = [
            (
                ModeOfTransport.feeder,
                vehicle_identifier.id,
                vehicle_identifier.vehicle_name,
                vehicle_identifier.service_name,
                vehicle_identifier.vehicle_arrival_time,
                "import",
                "inbound",
                10,
            ),
            (
                ModeOfTransport.feeder,
                vehicle_identifier.id,
                vehicle_identifier.vehicle_name,
                vehicle_identifier.service_name,
                vehicle_identifier.vehicle_arrival_time,
                "export",
                "outbound",
                8,
            ),
        ]

        with mock.patch.object(
            report,
            "_get_analysis",
            return_value=(plain_table, [ModeOfTransport.feeder]),
        ):
            figure = report.get_report_as_graph()

        for axis in figure.axes:
            number_rows, number_columns = axis.get_subplotspec().get_geometry()[:2]
            self.assertEqual((number_rows, number_columns), (2, 1))

        lines = [line for axis in figure.axes for line in axis.lines]
        self.assertTrue(lines)
        for line in lines:
            self.assertEqual(line.get_linestyle(), "None")
