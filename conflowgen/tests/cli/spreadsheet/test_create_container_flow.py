import datetime
import io
import os
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from unittest import mock

from conflowgen.cli.spreadsheet import (
    SCHEDULED_VEHICLES_SHEET,
    create_analyses,
    create_comparisons,
    create_container_flow,
    create_input_spreadsheet,
    create_previews,
)
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.create_container_flow import (
    ContainerFlowGenerationManager,
    ExportContainerFlowManager,
    _load_workbook_into_database,
)
from conflowgen.data_summaries.data_summaries_cache import DataSummariesCache
from conflowgen.database_connection.postgres_database_connection import (
    PostgresDatabaseIsMissingException,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.large_vehicle_schedule import Destination, Schedule
from openpyxl import load_workbook


class TestCreateContainerFlow(unittest.TestCase):
    @contextmanager
    def _temporary_spreadsheet(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(
                temporary_directory, "input_distributions.xlsx"
            )
            try:
                create_input_spreadsheet(spreadsheet_path, overwrite=False)
                if database_proxy.obj is not None:
                    database_proxy.obj.close()
                yield spreadsheet_path
            finally:
                if database_proxy.obj is not None:
                    database_proxy.obj.close()

    def test_scheduled_vehicles_are_added_through_port_call_manager(self):
        with self._temporary_spreadsheet() as spreadsheet_path:
            self._assert_scheduled_vehicles_added(spreadsheet_path)

    def test_preview_preparation_precedes_generation_and_analyses(self):
        with self._temporary_spreadsheet() as spreadsheet_path:
            self._assert_scheduled_vehicles_added(spreadsheet_path, reports=True)

    def test_missing_end_date_is_rejected(self):
        with self._temporary_spreadsheet() as spreadsheet_path:
            output = io.StringIO()
            with redirect_stdout(output), self.assertRaises(SystemExit) as error:
                create_previews(spreadsheet_path, overwrite=False)

            self.assertEqual(error.exception.code, 1)
            self.assertIn("Please specify an end date", output.getvalue())

    def test_create_previews_does_not_generate_containers(self):
        connected_database = mock.MagicMock()
        connected_database.output_path_without_ending = "scenario"
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow._load_workbook_into_database",
            return_value=connected_database,
        ) as load_workbook_into_database, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_previews_pdf"
        ) as create_pdf, mock.patch.object(
            ContainerFlowGenerationManager, "generate"
        ) as generate:
            create_previews("scenario.xlsx", overwrite=True)

        load_workbook_into_database.assert_called_once_with(
            "scenario.xlsx", "scenario.sqlite", overwrite=True
        )
        create_pdf.assert_called_once_with("scenario", overwrite=True)
        generate.assert_not_called()

    def test_create_analyses_uses_connected_output_path(self):
        connected_database = mock.MagicMock()
        connected_database.output_path_without_ending = "scenario"
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.connect_to_database_helper",
            return_value=connected_database,
        ) as connect_to_database_helper, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_analyses_pdf"
        ) as create_pdf:
            create_analyses("scenario.xlsx", "scenario.sqlite", overwrite=True)

        connect_to_database_helper.assert_called_once_with(
            "scenario.xlsx", overwrite=False
        )
        create_pdf.assert_called_once_with("scenario", overwrite=True)

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.create_comparisons_pdf")
    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database")
    def test_create_comparisons_uses_existing_database_and_default_output(self, connect, create_pdf):
        connect.return_value.output_path_without_ending = "scenario.v2"
        connect.return_value.container_flow_data_exists = True
        connect.return_value.scenario_name = "Scenario"
        with mock.patch.object(ContainerFlowGenerationManager, "generate") as generate, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_new_database"
        ) as create_database:
            create_comparisons("scenario.v2.sqlite", overwrite=True)

        connect.assert_called_once_with("scenario.v2.sqlite")
        create_pdf.assert_called_once_with("scenario.v2", overwrite=True, scenario_name="Scenario")
        generate.assert_not_called()
        create_database.assert_not_called()

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.create_comparisons_pdf")
    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database")
    def test_create_comparisons_honors_custom_output_path(self, connect, create_pdf):
        connect.return_value.container_flow_data_exists = True
        connect.return_value.scenario_name = "demo"
        source = "postgresql://localhost/conflowgen#demo"
        create_comparisons(source, "reports/custom.pdf")
        connect.assert_called_once_with(source)
        create_pdf.assert_called_once_with("reports/custom", overwrite=False, scenario_name="demo")

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.create_comparisons_pdf")
    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database")
    def test_create_comparisons_requires_generated_flow(self, connect, create_pdf):
        connect.return_value.container_flow_data_exists = False
        with self.assertRaisesRegex(ValueError, "Run create_container_flow first"):
            create_comparisons("scenario.sqlite")
        create_pdf.assert_not_called()

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.create_new_database")
    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database")
    def test_create_comparisons_never_creates_missing_database(self, connect, create_database):
        connect.side_effect = FileNotFoundError("missing.sqlite")
        with self.assertRaises(FileNotFoundError):
            create_comparisons("missing.sqlite", overwrite=True)
        create_database.assert_not_called()

    def test_container_flow_loads_workbook_and_generates(self):
        connected_database = mock.MagicMock()
        connected_database.output_path_without_ending = "scenario"
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow._load_workbook_into_database",
            return_value=connected_database,
        ) as load_workbook_into_database, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
        ) as manager_class, mock.patch.object(
            ExportContainerFlowManager, "export"
        ):
            manager_class.return_value.container_flow_data_exists.return_value = False
            create_container_flow(
                "scenario.xlsx", "scenario.sqlite", overwrite=False
            )

        load_workbook_into_database.assert_called_once_with(
            "scenario.xlsx", "scenario.sqlite", overwrite=True
        )
        manager_class.return_value.generate.assert_called_once_with()

    def test_missing_postgresql_scenario_is_created(self):
        postgres_url = "postgresql://localhost/conflowgen#scenario"
        with (
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.openpyxl.load_workbook"
            ) as mock_load_workbook,
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database",
                side_effect=PostgresDatabaseIsMissingException,
            ) as connect,
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.create_new_database"
            ) as create_new,
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._read_generation_properties",
                return_value=self._valid_properties(),
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._parse_ramp_periods"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationService"
            ),
            mock.patch("conflowgen.cli.spreadsheet.create_container_flow.Schedule"),
            mock.patch("conflowgen.cli.spreadsheet.create_container_flow.read_distributions"),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.add_scheduled_vehicles"
            ),
            mock.patch.object(DataSummariesCache, "reset_cache"),
        ):
            connected_database = _load_workbook_into_database(
                "scenario.xlsx", postgres_url, overwrite=True
            )

        connect.assert_called_once_with(postgres_url)
        create_new.assert_called_once_with(postgres_url, overwrite=True)
        self.assertIs(connected_database, create_new.return_value)
        mock_load_workbook.return_value.close.assert_called_once_with()

    def test_outdated_template_logs_warning(self):
        workbook = mock.MagicMock()
        workbook.sheetnames = ["ConFlowGen metadata"]
        workbook.__getitem__.return_value.__getitem__.return_value.value = "0.0.0"
        connected_database = mock.MagicMock()
        with (
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.openpyxl.load_workbook",
                return_value=workbook,
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_database_helper",
                return_value=connected_database,
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._read_generation_properties",
                return_value=self._valid_properties(),
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._parse_ramp_periods"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.read_distributions"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.add_scheduled_vehicles"
            ),
            self.assertLogs("conflowgen", level="WARNING") as logs,
        ):
            _load_workbook_into_database("input.xlsx", "output.sqlite")

        self.assertTrue(any("Excel template format version mismatch" in line for line in logs.output))
        workbook.close.assert_called_once_with()

    def test_generation_sheet_version_mismatch_logs_warning(self):
        from conflowgen.cli.spreadsheet.create_container_flow import (
            _read_generation_properties,
        )

        sheet = mock.MagicMock()
        sheet.max_row = DEFAULT_ROW_OFFSET_OF_TABLE + 3
        values = {
            "B5": mock.Mock(value="conflowgen_version"),
            "C5": mock.Mock(value="different-version"),
            "B6": mock.Mock(value="start_date"),
            "C6": mock.Mock(value=datetime.date(2025, 1, 1)),
            "B7": mock.Mock(value="end_date"),
            "C7": mock.Mock(value=datetime.date(2025, 1, 31)),
        }
        sheet.__getitem__.side_effect = values.__getitem__

        with self.assertLogs("conflowgen", level="WARNING") as logs:
            _read_generation_properties(sheet)

        self.assertTrue(any("Container flow generation version mismatch" in line for line in logs.output))

    def test_missing_expected_sheets_log_warnings(self):
        workbook = mock.MagicMock()
        workbook.sheetnames = ["ConFlowGen metadata"]
        workbook.__getitem__.return_value.__getitem__.return_value.value = "0.0.1"
        with (
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.openpyxl.load_workbook",
                return_value=workbook,
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_database_helper",
                return_value=mock.MagicMock(),
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._read_generation_properties",
                return_value=self._valid_properties(),
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._parse_ramp_periods"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.read_distributions"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.add_scheduled_vehicles"
            ),
            self.assertLogs("conflowgen", level="WARNING") as logs,
        ):
            _load_workbook_into_database("input.xlsx", "output.sqlite")

        self.assertTrue(any("expected 'Container flow generation' sheet" in line for line in logs.output))

    @staticmethod
    def _valid_properties():
        return {
            "start_date": datetime.date(2025, 1, 1),
            "end_date": datetime.date(2025, 1, 31),
            "ramp_up_period": 0,
            "ramp_down_period": 0,
        }

    def _assert_scheduled_vehicles_added(self, spreadsheet_path, reports=False):
        workbook = load_workbook(spreadsheet_path)
        properties_sheet = workbook["Container flow generation"]
        property_rows = {
            properties_sheet.cell(row=row_index, column=2).value: row_index
            for row_index in range(4, properties_sheet.max_row + 1)
        }
        properties_sheet.cell(
            row=property_rows["start_date"],
            column=3,
            value=datetime.date(2025, 1, 1),
        )
        properties_sheet.cell(
            row=property_rows["end_date"],
            column=3,
            value=datetime.date(2025, 1, 31),
        )
        sheet = workbook[SCHEDULED_VEHICLES_SHEET]
        sheet.append(
            [
                None,
                ModeOfTransport.feeder.value,
                "LX050",
                datetime.date(2025, 1, 3),
                datetime.time(11, 30),
                800,
                200,
                7,
                "DEBRV",
                0.6,
            ]
        )
        sheet.append(
            [
                None,
                ModeOfTransport.feeder.value,
                "LX050",
                datetime.date(2025, 1, 3),
                datetime.time(11, 30),
                800,
                200,
                7,
                "RULED",
                0.4,
            ]
        )
        sheet.append(
            [
                None,
                ModeOfTransport.train.value,
                "JR03A",
                datetime.date(2025, 1, 4),
                datetime.time(17),
                90,
                75,
                -1,
                None,
                None,
            ]
        )
        workbook.save(spreadsheet_path)
        workbook.close()

        events = []
        with mock.patch.object(
            ContainerFlowGenerationManager, "generate"
        ) as generate, mock.patch.object(
            ExportContainerFlowManager, "export"
        ), mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_previews_pdf"
        ) as create_previews_pdf_mock, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_analyses_pdf"
        ) as create_analyses_pdf_mock:
            generate.side_effect = lambda: events.append("generate")

            def write_previews(file_path_without_ending, **_kwargs):
                events.append("previews")
                with open(file_path_without_ending + "_previews.pdf", "wb") as file:
                    file.write(b"previews")

            create_previews_pdf_mock.side_effect = write_previews
            create_analyses_pdf_mock.side_effect = (
                lambda *_args, **_kwargs: events.append("analyses")
            )
            database_path = os.path.splitext(spreadsheet_path)[0] + ".sqlite"
            create_previews(
                spreadsheet_path,
                database_path,
                overwrite=False,
            )
            create_container_flow(
                spreadsheet_path,
                database_path,
                overwrite=False,
                analyses=reports,
            )

        expected_events = ["previews", "generate"]
        if reports:
            expected_events.append("analyses")
        self.assertEqual(events, expected_events)
        report_base_path = os.path.splitext(spreadsheet_path)[0]
        create_previews_pdf_mock.assert_called_once_with(
            report_base_path, overwrite=False
        )
        if reports:
            create_analyses_pdf_mock.assert_called_once_with(
                report_base_path, overwrite=False
            )

        self.assertEqual(Schedule.select().count(), 7)

        feeder = Schedule.get(
            (Schedule.service_name == "LX050")
            & (Schedule.vehicle_type == ModeOfTransport.feeder)
        )
        self.assertEqual(feeder.vehicle_arrives_at, datetime.date(2025, 1, 3))
        self.assertEqual(feeder.vehicle_arrives_at_time, datetime.time(11, 30))
        self.assertEqual(feeder.average_vehicle_capacity, 800)
        self.assertEqual(feeder.average_inbound_container_volume, 200)
        self.assertEqual(feeder.vehicle_arrives_every_k_days, 7)
        feeder_destinations = list(
            Destination.select()
            .where(Destination.belongs_to_schedule == feeder)
            .order_by(Destination.sequence_id)
        )
        self.assertEqual(
            [
                (destination.destination_name, destination.fraction)
                for destination in feeder_destinations
            ],
            [("DEBRV", 0.6), ("RULED", 0.4)],
        )

        train = Schedule.get(
            (Schedule.service_name == "JR03A")
            & (Schedule.vehicle_type == ModeOfTransport.train)
        )
        self.assertEqual(train.vehicle_arrives_every_k_days, -1)
        self.assertEqual(
            Destination.select()
            .where(Destination.belongs_to_schedule == train)
            .count(),
            0,
        )


class TestCreateContainerFlowExitConditions(unittest.TestCase):
    @staticmethod
    def _valid_properties():
        return {
            "start_date": datetime.date(2025, 1, 1),
            "end_date": datetime.date(2025, 1, 31),
            "ramp_up_period": 0,
            "ramp_down_period": 0,
        }

    @staticmethod
    def _workbook_with_properties(properties):
        sheet = mock.MagicMock()
        sheet.max_row = DEFAULT_ROW_OFFSET_OF_TABLE + len(properties)
        cells = {}
        for row_index, (key, value) in enumerate(
            properties.items(), start=DEFAULT_ROW_OFFSET_OF_TABLE + 1
        ):
            cells[f"B{row_index}"] = mock.Mock(value=key)
            cells[f"C{row_index}"] = mock.Mock(value=value)
        sheet.__getitem__.side_effect = cells.__getitem__
        workbook = mock.MagicMock()
        workbook.__getitem__.return_value = sheet
        return workbook

    def _assert_exit_for_properties(self, properties, expected_message):
        workbook = self._workbook_with_properties(properties)
        output = io.StringIO()
        with (
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.os.path.isfile",
                side_effect=lambda path: path == "input.xlsx",
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.openpyxl.load_workbook",
                return_value=workbook,
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.create_new_database"
            ),
            mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as error,
        ):
            create_previews("input.xlsx", overwrite=False)

        self.assertEqual(error.exception.code, 1)
        self.assertIn(expected_message, output.getvalue())

    def test_missing_start_date_is_rejected(self):
        properties = self._valid_properties()
        properties["start_date"] = None

        self._assert_exit_for_properties(properties, "Please specify a start date")

    def test_invalid_generation_date_is_rejected(self):
        properties = self._valid_properties()
        properties["start_date"] = "not-a-date"

        self._assert_exit_for_properties(
            properties, "Please specify valid start and end dates"
        )

    def test_ramp_up_period_before_start_date_is_rejected(self):
        properties = self._valid_properties()
        properties["ramp_up_period"] = datetime.date(2024, 12, 31)

        self._assert_exit_for_properties(
            properties, "Ramp-up period must be a date after the start date"
        )

    def test_ramp_down_period_after_end_date_is_rejected(self):
        properties = self._valid_properties()
        properties["ramp_up_period"] = datetime.date(2025, 1, 2)
        properties["ramp_down_period"] = datetime.date(2025, 2, 1)

        self._assert_exit_for_properties(
            properties, "Ramp-down period must be a date before the end date"
        )

    def test_invalid_ramp_periods_are_rejected(self):
        properties = self._valid_properties()
        properties["ramp_up_period"] = "not-a-date"

        self._assert_exit_for_properties(
            properties, "Please specify valid ramp-up and ramp-down durations"
        )
