from __future__ import annotations

import datetime
import logging

from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.application.repositories.container_flow_generation_properties_repository import (
    ContainerFlowGenerationPropertiesRepository,
)
from conflowgen.application.repositories.table_modification_repository import (
    TableModificationRepository,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.flow_generator.container_flow_generation_service import (
    ContainerFlowGenerationService,
)
from conflowgen.metadata import __version__


class ContainerFlowGenerationManager:
    """
    This manager provides the interface to set the properties (i.e., not the distributions that are handled elsewhere)
    and trigger the synthetic container flow generation.
    If not provided, `default values <notebooks/input_distributions.ipynb#Default-Values>`_ are used automatically.
    """

    def __init__(self):
        self.container_flow_generation_service = ContainerFlowGenerationService()
        self.container_flow_generation_properties_repository = (
            ContainerFlowGenerationPropertiesRepository()
        )
        self.logger = logging.getLogger("conflowgen")

    def set_properties(
        self,
        start_date: datetime.date,
        end_date: datetime.date,
        name: str | None = None,
        transportation_buffer: float | None = None,
        ramp_up_period: datetime.timedelta | None = None,
        ramp_down_period: datetime.timedelta | None = None,
    ) -> None:
        """
        Args:
            start_date: The earliest day any scheduled vehicle arrives. Trucks that drop off containers might arrive
                earlier though.
            end_date: The latest day any scheduled vehicle arrives. Trucks that pick up containers might arrive later
                though.
            name: The name of the generated synthetic container flow which helps to distinguish different scenarios.
            transportation_buffer: Determines how many percent more of the inbound journey capacity is used at most to
                transport containers on the outbound journey.
            ramp_up_period: The period at the beginning during which yard occupancy gradually increases.
                During the ramp-up period, the share of transshipment containers on outbound journey is reduced.
            ramp_down_period: The period at the end during which operations gradually fade out.
                During the ramp-down period, inbound container volumes are scaled down, reducing the number of new
                import, export, and transshipment containers in the yard during this period..
        """

        properties = self.container_flow_generation_properties_repository.get_container_flow_generation_properties()

        if name is not None:
            properties.name = name

        properties.start_date = start_date
        properties.end_date = end_date

        if ramp_up_period:
            properties.ramp_up_period = (
                ramp_up_period.total_seconds() / 86400
            )  # in days as float
        else:
            properties.ramp_up_period = 0

        if ramp_down_period:
            properties.ramp_down_period = (
                ramp_down_period.total_seconds() / 86400
            )  # in days as float
        else:
            properties.ramp_down_period = 0

        if transportation_buffer is not None:
            properties.transportation_buffer = transportation_buffer

        properties.conflowgen_version = __version__

        self.container_flow_generation_properties_repository.set_container_flow_generation_properties(
            properties
        )
        DataSummariesCache.reset_cache()

    def get_properties(
        self,
    ) -> dict[str, str | datetime.date | float | int]:
        """
        Returns:
            The properties of the container flow.
        """
        properties: ContainerFlowGenerationProperties = \
            self.container_flow_generation_properties_repository.get_container_flow_generation_properties()
        return {
            "name": properties.name,
            "start_date": properties.start_date,
            "end_date": properties.end_date,
            "transportation_buffer": properties.transportation_buffer,
            "ramp_up_period": properties.ramp_up_period,
            "ramp_down_period": properties.ramp_down_period,
            "conflowgen_version": properties.conflowgen_version,
        }

    def container_flow_data_exists(self) -> bool:
        """
        When an existing database is opened, pre-existing container flow data could already be stored inside.
        Invoking :meth:`.ContainerFlowGenerationManager.generate` again would reset that stored data.
        You might want to skip that set and just re-use the data already stored in the database.

        Returns:
            Whether container flow data exists in the database.
        """
        return self.container_flow_generation_service.container_flow_data_exists()

    def container_flow_data_is_up_to_date(self) -> bool:
        """
        Check whether stored container flow data still matches the schedules, generation properties and input
        distributions used during the last successful generation.

        The freshness check conservatively returns false for data generated before input tracking was introduced
        or if generation was interrupted. Use :meth:`.ContainerFlowGenerationManager.get_modified_input_tables`
        to identify the affected input tables. UTC timestamps are available through
        :meth:`.ContainerFlowGenerationManager.get_input_table_last_modified` and
        :meth:`.ContainerFlowGenerationManager.get_last_successful_generation`.

        This tracks writes, not semantic differences: writing the same values again may invalidate a generated flow.
        Random seed state and direct edits to generated output tables do not participate in this check.
        As with generation itself, running multiple generators concurrently against the same scenario is not supported.

        Returns:
            Whether stored container flow data exists and its tracked input revisions are current.
        """
        return self.container_flow_data_exists() and not self.get_modified_input_tables()

    def get_modified_input_tables(self) -> list[str]:
        """Return input table names changed since the stored flow was generated.

        If no successful tracked generation exists, all input tables are returned conservatively.
        Random seeds and generated output tables are not considered scenario inputs for this check.
        """
        return TableModificationRepository.get_modified_input_tables()

    def get_input_table_last_modified(self) -> dict[str, datetime.datetime | None]:
        """Return last recorded write timestamps by input table, as naive UTC datetimes.

        A value of None indicates that no write has been recorded since tracking was installed.
        """
        return TableModificationRepository.get_input_table_last_modified()

    def get_last_successful_generation(self) -> datetime.datetime | None:
        """Return the completion time (naive UTC) of the stored flow, if known.

        An interrupted generation or an existing database without generation metadata returns None.
        """
        return TableModificationRepository.get_last_successful_generation()

    def generate(self, overwrite: bool = True, seed: int | None = None) -> None:
        """
        Generate the synthetic container flow according to all the information stored in the database so far.
        This triggers a multistep procedure of generating vehicles and the containers which are delivered or picked up
        by the vehicles.
        This process is described in the Section
        `Data Generation Process <background.rst#data-generation-process>`_.
        The invocation of this method overwrites any already existent data in the database.
        Consider checking for
        :meth:`.ContainerFlowGenerationManager.container_flow_data_exists`
        and skip invoking this method.

        Arguments:
            overwrite:
                Whether to overwrite existing container flow data.
                Defaults to :py:obj:`True`.
            seed:
                Overrides all random seeds for this invocation only, so that the same inputs and the same seed result in
                the same container flow (apart from database-generated IDs).
                The stored random seeds are neither used nor changed.
                Defaults to :py:obj:`None`, i.e., the stored random seeds apply.
        """
        if not overwrite and self.container_flow_data_exists():
            self.logger.debug(
                "Data already exists and it was not asked to overwrite existent data, skip this."
            )
            return
        self.container_flow_generation_service.generate(seed=seed)
