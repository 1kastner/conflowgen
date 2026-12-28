import datetime
import logging

from peewee import PostgresqlDatabase

from conflowgen.application.reports.container_flow_statistics_report import (
    ContainerFlowStatisticsReport,
)
from conflowgen.application.repositories.container_flow_generation_properties_repository import (
    ContainerFlowGenerationPropertiesRepository,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.random_order import reload_random_order_seed
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
    TruckArrivalInformationForPickup,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.factories.container_factory import ContainerFactory
from conflowgen.domain_models.vehicle import (
    Barge,
    DeepSeaVessel,
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)
from conflowgen.flow_generator.allocate_space_for_containers_delivered_by_truck_service import (
    AllocateSpaceForContainersDeliveredByTruckService,
)
from conflowgen.flow_generator.assign_destination_to_container_service import (
    AssignDestinationToContainerService,
)
from conflowgen.flow_generator.large_scheduled_vehicle_creation_service import (
    LargeScheduledVehicleCreationService,
)
from conflowgen.flow_generator.large_scheduled_vehicle_for_onward_transportation_manager import (
    LargeScheduledVehicleForOnwardTransportationManager,
)
from conflowgen.flow_generator.truck_for_export_containers_manager import (
    TruckForExportContainersManager,
)
from conflowgen.flow_generator.truck_for_import_containers_manager import (
    TruckForImportContainersManager,
)
from conflowgen.tools.distribution_approximator import DistributionApproximator


class ContainerFlowGenerationService:
    def __init__(self):
        self.logger = logging.getLogger("conflowgen")
        self.container_factory = ContainerFactory()
        self.truck_for_import_containers_manager = TruckForImportContainersManager()
        self.truck_for_export_containers_manager = TruckForExportContainersManager()
        self.large_scheduled_vehicle_creation_service = (
            LargeScheduledVehicleCreationService(
                container_factory=self.container_factory
            )
        )
        self.large_scheduled_vehicle_for_onward_transportation_manager = (
            LargeScheduledVehicleForOnwardTransportationManager()
        )
        self.allocate_space_for_containers_delivered_by_truck_service = (
            AllocateSpaceForContainersDeliveredByTruckService(
                container_factory=self.container_factory
            )
        )
        self.assign_destination_to_container_service = (
            AssignDestinationToContainerService()
        )

    def _update_generation_properties_and_distributions(self):
        self.container_flow_generation_properties_manager = (
            ContainerFlowGenerationPropertiesRepository()
        )
        container_flow_generation_properties = self.container_flow_generation_properties_manager.get_container_flow_generation_properties()

        self.container_flow_start_date: datetime.date = (
            container_flow_generation_properties.start_date
        )
        self.container_flow_end_date: datetime.date = (
            container_flow_generation_properties.end_date
        )
        assert self.container_flow_start_date < self.container_flow_end_date

        ramp_up_period = container_flow_generation_properties.ramp_up_period
        ramp_down_period = container_flow_generation_properties.ramp_down_period
        self.ramp_up_period_end = datetime.datetime.combine(
            self.container_flow_start_date, datetime.time(hour=0, minute=0, second=0)
        ) + datetime.timedelta(days=ramp_up_period)
        self.ramp_down_period_start = datetime.datetime.combine(
            self.container_flow_end_date, datetime.time(hour=0, minute=0, second=0)
        ) - datetime.timedelta(days=ramp_down_period)
        assert self.ramp_up_period_end <= self.ramp_down_period_start

        self.transportation_buffer: float = (
            container_flow_generation_properties.transportation_buffer
        )
        assert -1 < self.transportation_buffer

        self.large_scheduled_vehicle_for_onward_transportation_manager.reload_properties(
            transportation_buffer=self.transportation_buffer,
            ramp_up_period_end=self.ramp_up_period_end,
            ramp_down_period_start=self.ramp_down_period_start,
        )
        self.allocate_space_for_containers_delivered_by_truck_service.reload_distribution(
            transportation_buffer=self.transportation_buffer
        )

        self.truck_for_import_containers_manager.reload_distributions()
        self.truck_for_export_containers_manager.reload_distributions()

        self.large_scheduled_vehicle_creation_service.reload_properties(
            container_flow_start_date=self.container_flow_start_date,
            container_flow_end_date=self.container_flow_end_date,
            ramp_up_period_end=self.ramp_up_period_end,
            ramp_down_period_start=self.ramp_down_period_start,
        )

        self.assign_destination_to_container_service.reload_distributions()

    def _reload_random_number_generators(self) -> None:
        reload_random_order_seed()
        DistributionApproximator.reset_class_level_random()
        self.truck_for_import_containers_manager.reload_random_number_generator()
        self.truck_for_export_containers_manager.reload_random_number_generator()
        self.large_scheduled_vehicle_creation_service.reload_random_number_generator()
        self.large_scheduled_vehicle_for_onward_transportation_manager.reload_random_number_generator()
        self.allocate_space_for_containers_delivered_by_truck_service.reload_random_number_generator()
        self.assign_destination_to_container_service.reload_random_number_generator()

    @staticmethod
    def clear_previous_container_flow():
        Container.delete().execute()

        # Due to cascading foreign keys, Train, Feeder etc. are also deleted
        LargeScheduledVehicle.delete().execute()

        Truck.delete().execute()
        TruckArrivalInformationForDelivery.delete().execute()
        TruckArrivalInformationForPickup.delete().execute()

        active_db = database_proxy.obj
        if isinstance(active_db, PostgresqlDatabase):
            # PostgreSQL SERIAL sequences do not reset on DELETE; restart them so
            # regenerated IDs (used in deterministic random_order hashing) match a fresh DB.
            for model in (
                Container,
                LargeScheduledVehicle,
                DeepSeaVessel,
                Feeder,
                Barge,
                Train,
                Truck,
                TruckArrivalInformationForDelivery,
                TruckArrivalInformationForPickup,
            ):
                table_name = model._meta.table_name  # pylint: disable=protected-access,no-member
                schema = model._meta.schema  # pylint: disable=protected-access,no-member
                qualified_table = (
                    f'"{schema}"."{table_name}"' if schema else f'"{table_name}"'
                )
                active_db.execute_sql(
                    "SELECT setval(pg_get_serial_sequence(%s, 'id'), 1, false)",
                    (qualified_table,),
                )

    @staticmethod
    def container_flow_data_exists() -> bool:
        return len(Container.select().limit(1)) == 1

    def generate(self):
        self.logger.info("Resetting preview and analysis cache...")
        DataSummariesCache.reset_cache()
        self.logger.info("Remove previous data...")
        self.clear_previous_container_flow()
        self.logger.info("Reloading random number generators...")
        self._reload_random_number_generators()
        self.logger.info("Reloading properties and distributions...")
        self._update_generation_properties_and_distributions()

        self.logger.info(
            "Create fleet including their delivered containers for given time range for each schedule..."
        )
        self.large_scheduled_vehicle_creation_service.create()

        self.logger.info("Loading status of vehicles adhering to a schedule:")
        report = ContainerFlowStatisticsReport(
            transportation_buffer=self.transportation_buffer
        )
        report.generate()
        self.logger.info(report.get_text_representation())

        self.logger.info(
            "Assign containers that are picked up from the terminal by a vehicle adhering a schedule to "
            "their specific vehicle instance..."
        )
        self.large_scheduled_vehicle_for_onward_transportation_manager.choose_departing_vehicle_for_containers()

        self.logger.info("Loading status of vehicles adhering to a schedule:")
        report = ContainerFlowStatisticsReport(
            transportation_buffer=self.transportation_buffer
        )
        report.generate()
        self.logger.info(report.get_text_representation())

        self.logger.info("Generate trucks that pick up containers...")
        self.truck_for_import_containers_manager.generate_trucks_for_picking_up()

        self.logger.info("Generate containers that are delivered by trucks...")
        self.allocate_space_for_containers_delivered_by_truck_service.allocate()

        self.logger.info("Loading status of vehicles adhering to a schedule:")
        report = ContainerFlowStatisticsReport(
            transportation_buffer=self.transportation_buffer
        )
        report.generate()
        self.logger.info(report.get_text_representation())

        self.logger.info("Generate trucks that deliver containers...")
        self.truck_for_export_containers_manager.generate_trucks_for_delivering()

        self.logger.info("Assign containers to next destinations...")
        self.assign_destination_to_container_service.assign()

        self.logger.info("Container flow generation finished")

        self.logger.info("Final capacity status of vehicles adhering to a schedule:")
        report = ContainerFlowStatisticsReport(
            transportation_buffer=self.transportation_buffer
        )
        report.generate()
        self.logger.info(report.get_text_representation())
