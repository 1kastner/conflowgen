import datetime
import logging

from conflowgen.application.reports.container_flow_statistics_report import (
    ContainerFlowStatisticsReport,
)
from conflowgen.application.repositories.container_flow_generation_properties_repository import (
    ContainerFlowGenerationPropertiesRepository,
)
from conflowgen.application.repositories.random_seed_store_repository import (
    get_initialised_random_object,
)
from conflowgen.application.repositories.table_modification_repository import (
    TableModificationRepository,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.random_order import overridden_random_order_seed
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.vehicle import LargeScheduledVehicle, Truck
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
        self.truck_for_import_containers_manager = TruckForImportContainersManager()
        self.truck_for_export_containers_manager = TruckForExportContainersManager()
        self.large_scheduled_vehicle_creation_service = (
            LargeScheduledVehicleCreationService()
        )
        self.large_scheduled_vehicle_for_onward_transportation_manager = (
            LargeScheduledVehicleForOnwardTransportationManager()
        )
        self.allocate_space_for_containers_delivered_by_truck_service = (
            AllocateSpaceForContainersDeliveredByTruckService()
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

    def _reseed_random_number_generators(self, seed: int | None = None) -> None:
        # The services live longer than a single run, so each run must restart from the stored or passed seed
        DistributionApproximator.reseed(seed)
        for component in (
            self.truck_for_import_containers_manager,
            self.truck_for_export_containers_manager,
            self.large_scheduled_vehicle_creation_service,
            self.large_scheduled_vehicle_for_onward_transportation_manager,
            self.allocate_space_for_containers_delivered_by_truck_service,
            self.assign_destination_to_container_service,
        ):
            component.reseed(seed)

    @staticmethod
    def clear_previous_container_flow():
        Container.delete().execute()

        # Due to cascading foreign keys, Train, Feeder etc. are also deleted
        LargeScheduledVehicle.delete().execute()

        Truck.delete().execute()

    @staticmethod
    def container_flow_data_exists() -> bool:
        return len(Container.select().limit(1)) == 1

    def generate(self, seed: int | None = None):
        input_revisions = TableModificationRepository.begin_generation()
        self.logger.info("Resetting preview and analysis cache...")
        DataSummariesCache.reset_cache()
        self._reseed_random_number_generators(seed)
        random_order_bits = None
        if seed is not None:
            self.logger.info(
                "Use seed %s for this run instead of the stored random seeds", seed
            )
            random_order_bits = get_initialised_random_object("random_order", seed=seed).getrandbits(100)
        try:
            with overridden_random_order_seed(random_order_bits):
                self._generate_container_flow()
            TableModificationRepository.finish_generation(input_revisions)
        finally:
            DistributionApproximator.seed_override = None

    def _generate_container_flow(self) -> None:
        self.logger.info("Remove previous data...")
        self.clear_previous_container_flow()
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
