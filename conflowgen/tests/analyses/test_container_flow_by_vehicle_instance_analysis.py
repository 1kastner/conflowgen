import datetime
import unittest

from conflowgen.analyses.container_flow_by_vehicle_instance_analysis import (
    ContainerFlowByVehicleInstanceAnalysis,
)
from conflowgen.descriptive_datatypes import FlowDirection
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from conflowgen.domain_models.vehicle import Feeder, LargeScheduledVehicle, Truck
from conflowgen.tests.substitute_peewee_database import setup_sqlite_in_memory_db


class TestContainerFlowByVehicleInstanceAnalysis(unittest.TestCase):
    def setUp(self):
        self.sqlite_db = setup_sqlite_in_memory_db()
        self.addCleanup(self.sqlite_db.close)
        self.sqlite_db.create_tables(
            [Schedule, Destination, LargeScheduledVehicle, Feeder, Truck, Container]
        )
        self.arrival_time = datetime.datetime(2025, 1, 15, 12)
        schedule = Schedule.create(
            vehicle_type=ModeOfTransport.feeder,
            service_name="TestFeederService",
            vehicle_arrives_at=self.arrival_time.date(),
            vehicle_arrives_at_time=self.arrival_time.time(),
            average_vehicle_capacity=300,
            average_inbound_container_volume=300,
            vehicle_arrives_every_k_days=-1,
        )
        feeder = LargeScheduledVehicle.create(
            vehicle_name="TestFeeder1",
            capacity_in_teu=300,
            inbound_container_volume=300,
            scheduled_arrival=self.arrival_time,
            schedule=schedule,
        )
        Feeder.create(large_scheduled_vehicle=feeder)
        Container.create(
            weight=20,
            length=ContainerLength.twenty_feet,
            storage_requirement=StorageRequirement.standard,
            delivered_by=ModeOfTransport.feeder,
            delivered_by_large_scheduled_vehicle=feeder,
            picked_up_by=ModeOfTransport.feeder,
            picked_up_by_initial=ModeOfTransport.feeder,
            picked_up_by_large_scheduled_vehicle=feeder,
        )
        self.analysis = ContainerFlowByVehicleInstanceAnalysis()

    def _get_feeder_flow(self, **time_window):
        return self.analysis.get_container_flow_by_vehicle(
            vehicle_types=(ModeOfTransport.feeder,),
            **time_window,
        )

    def test_feeder_to_feeder_container_is_counted_inbound_and_outbound(self):
        container_flow = self._get_feeder_flow()

        feeder_flows = container_flow[ModeOfTransport.feeder]
        self.assertEqual(len(feeder_flows), 1)
        flow_by_direction = next(iter(feeder_flows.values()))
        self.assertEqual(
            flow_by_direction[FlowDirection.transshipment_flow],
            {"inbound": 1, "outbound": 1},
        )

    def test_container_before_start_time_is_excluded(self):
        container_flow = self._get_feeder_flow(
            start_date=self.arrival_time + datetime.timedelta(microseconds=1)
        )

        self.assertEqual(container_flow, {ModeOfTransport.feeder: {}})

    def test_container_after_end_time_is_excluded(self):
        container_flow = self._get_feeder_flow(
            end_date=self.arrival_time - datetime.timedelta(microseconds=1)
        )

        self.assertEqual(container_flow, {ModeOfTransport.feeder: {}})
