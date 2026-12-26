from __future__ import annotations

import datetime
import io
import os
import tempfile
import unittest
import uuid
from unittest import mock

import matplotlib.pyplot as plt
import plotly.graph_objects
from conflowgen.api.container_flow_generation_manager import (
    ContainerFlowGenerationManager,
)
from conflowgen.api.database_chooser import DatabaseChooser
from conflowgen.api.port_call_manager import PortCallManager
from conflowgen.cli.spreadsheet.create_reports import (
    create_analyses_pdf,
    create_previews_pdf,
)
from conflowgen.cli.spreadsheet.database_connector import connect_to_existing_database
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.create_tables import set_models_schema
from conflowgen.database_connection.postgres_database_connection import (
    PostgresConnectionConfig,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.tests.autoclose_matplotlib import UnitTestCaseWithMatplotlib

POSTGRES_TEST_URL = os.environ.get("CONFLOWGEN_POSTGRES_TEST_URL")


@unittest.skipUnless(
    POSTGRES_TEST_URL,
    "Set CONFLOWGEN_POSTGRES_TEST_URL to run PostgreSQL report integration tests",
)
class TestCreatePostgresqlReportsIntegration(UnitTestCaseWithMatplotlib):
    def setUp(self):
        self.scenario_name = f"test_reports_{uuid.uuid4().hex}"
        postgres_config = PostgresConnectionConfig.from_url(POSTGRES_TEST_URL)
        self.database_chooser = DatabaseChooser(
            database=DatabaseChooser.DatabaseType.POSTGRESQL,
            postgres_connection_config=postgres_config,
        )
        self.database_chooser.create_new_postgresql_database(self.scenario_name)

    def tearDown(self):
        if database_proxy.obj is not None:
            database_proxy.obj.close()
            database_proxy.initialize(None)
        set_models_schema(None)
        DataSummariesCache.reset_cache()
        if self.scenario_name in self.database_chooser.list_all_postgresql_databases():
            self.database_chooser.delete_postgresql_database(self.scenario_name)
        super().tearDown()

    @staticmethod
    def _png_bytes(*_args, **_kwargs):
        image = io.BytesIO()
        plt.imsave(image, [[0.5]], format="png")
        return image.getvalue()

    def test_exports_previews_and_analyses_from_postgresql(self):
        start_date = datetime.date.today()
        ContainerFlowGenerationManager().set_properties(
            name="PostgreSQL PDF report test",
            start_date=start_date,
            end_date=start_date + datetime.timedelta(days=7),
        )
        PortCallManager().add_service_that_calls_terminal(
            vehicle_type=ModeOfTransport.feeder,
            service_name="PDF test service",
            vehicle_arrives_at=start_date,
            vehicle_arrives_at_time=datetime.time(6),
            average_vehicle_capacity=100,
            average_inbound_container_volume=20,
            vehicle_arrives_every_k_days=7,
        )
        ContainerFlowGenerationManager().generate()
        self.assertGreater(Container.select().count(), 0)
        self.database_chooser.close_current_connection()

        with tempfile.TemporaryDirectory() as output_directory:
            with mock.patch.object(
                plotly.graph_objects.Figure,
                "to_image",
                side_effect=self._png_bytes,
            ), mock.patch(
                "conflowgen.cli.spreadsheet.database_connector.os.curdir",
                output_directory,
            ):
                postgres_url = f"{POSTGRES_TEST_URL}#{self.scenario_name}"
                connected_database = connect_to_existing_database(postgres_url)
                output_base = connected_database.output_path_without_ending
                create_previews_pdf(output_base)
                create_analyses_pdf(output_base)

            for report in ("previews", "analyses"):
                output_path = os.path.join(
                    output_directory, f"{self.scenario_name}_{report}.pdf"
                )
                with open(output_path, "rb") as pdf_file:
                    self.assertTrue(pdf_file.read().startswith(b"%PDF"))
