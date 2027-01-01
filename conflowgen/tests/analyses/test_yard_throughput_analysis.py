import datetime
import unittest

from conflowgen.analyses.yard_throughput_analysis import YardThroughputAnalysis
from conflowgen.analyses.yard_throughput_analysis_report import (
    YardThroughputAnalysisReport,
)
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.descriptive_datatypes import FlowDirection
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import (
    DeepSeaVessel,
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestYardThroughputAnalysis(unittest.TestCase):
    def setUp(self) -> None:
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.sqlite_db.create_tables(
            [
                Schedule,
                Container,
                LargeScheduledVehicle,
                Train,
                Truck,
                Destination,
                Feeder,
                DeepSeaVessel,
            ]
        )
        self.sqlite_db.create_tables([ContainerFlowGenerationProperties])
        ContainerFlowGenerationProperties.create(
            start_date=datetime.datetime(2021, 12, 1), end_date=datetime.datetime(2021, 12, 6)
        )
        self.analysis = YardThroughputAnalysis()

    def _create_train(self, arrival: datetime.datetime) -> LargeScheduledVehicle:
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.train,
            service_name=f"TestTrainService{arrival.isoformat()}",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=90,
            average_inbound_container_volume=90,
        )
        lsv = LargeScheduledVehicle.create(
            vehicle_name="TestTrain",
            capacity_in_teu=90,
            inbound_container_volume=90,
            scheduled_arrival=arrival,
            schedule=schedule,
        )
        Train.create(large_scheduled_vehicle=lsv)
        return lsv

    def _create_vessel(
        self, arrival: datetime.datetime, vehicle_type: ModeOfTransport = ModeOfTransport.feeder
    ) -> LargeScheduledVehicle:
        schedule = Schedule.create(
            vehicle_type=vehicle_type,
            service_name=f"TestVesselService{arrival.isoformat()}",
            vehicle_arrives_at=arrival.date(),
            vehicle_arrives_at_time=arrival.time(),
            average_vehicle_capacity=5000,
            average_inbound_container_volume=5000,
        )
        lsv = LargeScheduledVehicle.create(
            vehicle_name="TestVessel",
            capacity_in_teu=5000,
            inbound_container_volume=5000,
            scheduled_arrival=arrival,
            schedule=schedule,
        )
        if vehicle_type == ModeOfTransport.feeder:
            Feeder.create(large_scheduled_vehicle=lsv)
        elif vehicle_type == ModeOfTransport.deep_sea_vessel:
            DeepSeaVessel.create(large_scheduled_vehicle=lsv)
        return lsv

    @staticmethod
    def _create_container(length, **kwargs) -> None:
        Container.create(
            weight=20,
            length=length,
            storage_requirement=StorageRequirement.standard,
            **kwargs,
        )

    def test_with_no_data(self):
        self.assertEqual({}, self.analysis.get_throughput_over_time())

    def test_daily_throughput_defaults_to_inbound(self):
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )
        self._create_container(
            ContainerLength.twenty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.feeder,
            picked_up_by_initial=ModeOfTransport.feeder,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        inbound = self.analysis.get_throughput_over_time()
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 2},
            inbound,
        )
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 2},
            self.analysis.get_throughput_over_time(direction="inbound"),
        )
        self.assertEqual(
            {datetime.datetime(2021, 12, 3): 2},
            self.analysis.get_throughput_over_time(direction="outbound"),
        )

    def test_weekly_throughput(self):
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)  # Wednesday
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)  # Friday
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        weekly = self.analysis.get_throughput_over_time(period="week")
        # The inbound container is counted in the week starting Monday 2021-11-29.
        self.assertEqual(
            {datetime.datetime(2021, 11, 29): 1},
            weekly,
        )

    def test_monthly_throughput(self):
        day_1 = datetime.datetime(2021, 12, 1, 22, 0)
        day_3 = datetime.datetime(2021, 12, 3, 6, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        monthly = self.analysis.get_throughput_over_time(period="month")
        # The inbound container is counted in December 2021.
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 1},
            monthly,
        )

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(period="year")

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(direction="both")

    def test_flow_direction_filter(self):
        """Test filtering by flow direction: import, export, transshipment."""
        day_1 = datetime.datetime(2021, 12, 1, 10, 0)
        day_2 = datetime.datetime(2021, 12, 2, 10, 0)
        day_3 = datetime.datetime(2021, 12, 3, 10, 0)

        inbound_vessel = self._create_vessel(day_1, ModeOfTransport.feeder)
        outbound_vessel = self._create_vessel(day_3, ModeOfTransport.deep_sea_vessel)
        inbound_train = self._create_train(day_2)
        outbound_train = self._create_train(day_3)

        # import_flow: delivered by vessel, picked up by train
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=inbound_vessel,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )
        # export_flow: delivered by train, picked up by vessel
        self._create_container(
            ContainerLength.twenty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            picked_up_by_large_scheduled_vehicle=outbound_vessel,
        )
        # transshipment_flow: delivered by vessel, picked up by vessel
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=inbound_vessel,
            picked_up_by=ModeOfTransport.deep_sea_vessel,
            picked_up_by_initial=ModeOfTransport.deep_sea_vessel,
            picked_up_by_large_scheduled_vehicle=outbound_vessel,
        )

        # No filter: all 3 containers counted (arrive day 1, day 2; depart day 3)
        all_throughput = self.analysis.get_throughput_over_time()
        self.assertEqual(
            {
                datetime.datetime(2021, 12, 1): 2,  # 2 arrive (import + transshipment)
                datetime.datetime(2021, 12, 2): 1,  # 1 arrives (export)
            },
            all_throughput,
        )

        # Filter by import_flow (enum)
        import_only = self.analysis.get_throughput_over_time(
            flow_direction=FlowDirection.import_flow
        )
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 1},
            import_only,
        )

        # Filter by export_flow (string value)
        # The inbound and outbound movements occur on different days.
        self.assertEqual(
            {datetime.datetime(2021, 12, 2): 1},
            self.analysis.get_throughput_over_time(direction="inbound", flow_direction="export"),
        )
        export_only = self.analysis.get_throughput_over_time(direction="outbound", flow_direction="export")
        self.assertEqual(
            {datetime.datetime(2021, 12, 3): 1},
            export_only,
        )

        # Filter by transshipment_flow (enum)
        transshipment_only = self.analysis.get_throughput_over_time(
            flow_direction=FlowDirection.transshipment_flow
        )
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 1},
            transshipment_only,
        )

        # Filter by collection of flow directions
        import_and_export = self.analysis.get_throughput_over_time(
            flow_direction=[FlowDirection.import_flow, FlowDirection.export_flow]
        )
        self.assertEqual(
            {
                datetime.datetime(2021, 12, 1): 1,  # 1 import arrives
                datetime.datetime(2021, 12, 2): 1,  # 1 export arrives
            },
            import_and_export,
        )

    def test_undefined_flow_direction_filter(self):
        day_1 = datetime.datetime(2021, 12, 1, 10, 0)
        day_3 = datetime.datetime(2021, 12, 3, 10, 0)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)

        # Train-to-train movements do not match import, export, or transshipment.
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        undefined_only = self.analysis.get_throughput_over_time(
            flow_direction="undefined"
        )
        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 1},
            undefined_only,
        )

        for flow_direction in ("import", "export", "transshipment"):
            with self.subTest(flow_direction=flow_direction):
                self.assertEqual(
                    {},
                    self.analysis.get_throughput_over_time(
                        flow_direction=flow_direction
                    ),
                )

    def test_invalid_flow_direction(self):
        with self.assertRaises(ValueError):
            self.analysis.get_throughput_over_time(flow_direction="sideways")

    def test_flow_direction_with_inbound_outbound(self):
        """Test flow_direction filter combined with direction filter."""
        day_1 = datetime.datetime(2021, 12, 1, 10, 0)
        day_3 = datetime.datetime(2021, 12, 3, 10, 0)

        inbound_vessel = self._create_vessel(day_1, ModeOfTransport.feeder)
        outbound_train = self._create_train(day_3)

        # import_flow container
        self._create_container(
            ContainerLength.forty_feet,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=inbound_vessel,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )

        # import_flow, inbound only
        result = self.analysis.get_throughput_over_time(
            direction="inbound", flow_direction=FlowDirection.import_flow
        )
        self.assertEqual({datetime.datetime(2021, 12, 1): 1}, result)

        # import_flow, outbound only
        result = self.analysis.get_throughput_over_time(
            direction="outbound", flow_direction="import"
        )
        self.assertEqual({datetime.datetime(2021, 12, 3): 1}, result)

        # export_flow, inbound only (should be empty since the only container is import)
        result = self.analysis.get_throughput_over_time(
            direction="inbound", flow_direction=FlowDirection.export_flow
        )
        self.assertEqual({}, result)

    def test_report_as_text(self):
        report = YardThroughputAnalysisReport().get_report_as_text()
        self.assertIn("maximum daily yard throughput", report)
        self.assertIn("average daily yard throughput", report)

    def test_report_combines_inbound_and_outbound_with_empty_periods(self):
        day_1 = datetime.datetime(2021, 12, 1, 10)
        day_3 = datetime.datetime(2021, 12, 3, 10)
        inbound_train = self._create_train(day_1)
        outbound_train = self._create_train(day_3)
        self._create_container(
            ContainerLength.twenty_feet,
            delivered_by=ModeOfTransport.train,
            delivered_by_large_scheduled_vehicle=inbound_train,
            picked_up_by=ModeOfTransport.train,
            picked_up_by_initial=ModeOfTransport.train,
            picked_up_by_large_scheduled_vehicle=outbound_train,
        )
        report = YardThroughputAnalysisReport()
        self.assertEqual(
            {
                datetime.datetime(2021, 12, 1): 1,
                datetime.datetime(2021, 12, 2): 0,
                datetime.datetime(2021, 12, 3): 1,
            },
            report._get_throughput("both", "day", None, None, "all"),
        )
        self.assertIn("0.7", report.get_report_as_text())
        ax = report.get_report_as_graph(flow_direction=FlowDirection.undefined, figsize=(10, 5))
        self.assertEqual([1, 0, 1], list(ax.lines[0].get_ydata()))
        self.assertEqual("Actual", ax.lines[0].get_label())
        self.assertAlmostEqual(2 / 3, ax.lines[1].get_ydata()[0])
        self.assertEqual("Average (0.7 boxes)", ax.lines[1].get_label())
        self.assertIn("(undefined)", ax.get_title())
        self.assertEqual((10, 5), tuple(ax.figure.get_size_inches()))

        self.assertEqual(
            {datetime.datetime(2021, 12, 1): 1},
            report._get_throughput("both", "day", None, day_1, "all"),
        )
        self.assertEqual(
            {datetime.datetime(2021, 11, 29): 2},
            report._get_throughput("both", "week", None, None, "all"),
        )

    def test_report_as_text_weekly(self):
        report = YardThroughputAnalysisReport().get_report_as_text(period="week")
        self.assertIn("maximum weekly yard throughput", report)
        self.assertIn("average weekly yard throughput", report)

    def test_report_as_text_monthly(self):
        report = YardThroughputAnalysisReport().get_report_as_text(period="month")
        self.assertIn("maximum monthly yard throughput", report)
        self.assertIn("average monthly yard throughput", report)

    def test_report_graph_no_data_with_figsize_and_existing_axes(self):
        report = YardThroughputAnalysisReport()
        ax = report.get_report_as_graph(figsize=(8, 4))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))
        self.assertEqual(0, len(ax.lines))
        self.assertTrue(any(text.get_text() == "No data" for text in ax.texts))
        self.assertIs(ax, report.get_report_as_graph(ax=ax, figsize=(12, 6)))
        self.assertEqual((8, 4), tuple(ax.figure.get_size_inches()))
