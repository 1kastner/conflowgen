import datetime
import io
import os
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from unittest import mock

from conflowgen.cli.spreadsheet import (
    SCHEDULED_VEHICLES_SHEET,
    create_container_flow,
    create_input_spreadsheet,
    create_previews,
)
from conflowgen.cli.spreadsheet.constants import DEFAULT_ROW_OFFSET_OF_TABLE
from conflowgen.cli.spreadsheet.create_container_flow import (
    ContainerFlowGenerationManager,
    ExportContainerFlowManager,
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
        with mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow._prepare_container_flow_database",
            return_value="scenario",
        ) as prepare, mock.patch(
            "conflowgen.cli.spreadsheet.create_container_flow.create_previews_pdf"
        ) as create_pdf, mock.patch.object(
            ContainerFlowGenerationManager, "generate"
        ) as generate:
            create_previews("scenario.xlsx", overwrite=True)

        prepare.assert_called_once_with("scenario.xlsx", True)
        create_pdf.assert_called_once_with("scenario", overwrite=True)
        generate.assert_not_called()

    def test_container_flow_prepares_scenario_when_previews_are_missing(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(temporary_directory, "input.xlsx")
            with open(spreadsheet_path, "wb") as file:
                file.write(b"workbook")
            with mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._prepare_container_flow_database",
                return_value=os.path.splitext(spreadsheet_path)[0],
            ) as prepare, mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database"
            ), mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ) as manager_class, mock.patch.object(
                ExportContainerFlowManager, "export"
            ):
                manager_class.return_value.container_flow_data_exists.return_value = False
                create_container_flow(spreadsheet_path, overwrite=False)

            prepare.assert_called_once_with(
                spreadsheet_path, False, include_preview_output=False
            )
            manager_class.return_value.generate.assert_called_once_with()

    def test_container_flow_prepares_fresh_scenario_when_previews_are_stale(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(temporary_directory, "input.xlsx")
            sqlite_path = os.path.join(temporary_directory, "input.sqlite")
            previews_path = os.path.join(temporary_directory, "input_previews.pdf")
            for path in (spreadsheet_path, sqlite_path, previews_path):
                with open(path, "wb") as file:
                    file.write(b"test")
            os.utime(sqlite_path, (1, 1))
            os.utime(previews_path, (1, 1))
            with mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._prepare_container_flow_database",
                return_value=os.path.splitext(spreadsheet_path)[0],
            ) as prepare, mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database"
            ), mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ) as manager_class, mock.patch.object(
                ExportContainerFlowManager, "export"
            ):
                manager_class.return_value.container_flow_data_exists.return_value = False
                create_container_flow(spreadsheet_path, overwrite=False)

            prepare.assert_called_once_with(
                spreadsheet_path, False, include_preview_output=False
            )
            manager_class.return_value.generate.assert_called_once_with()

    def test_container_flow_reuses_current_previews(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            spreadsheet_path = os.path.join(temporary_directory, "input.xlsx")
            for path in (
                spreadsheet_path,
                os.path.join(temporary_directory, "input.sqlite"),
                os.path.join(temporary_directory, "input_previews.pdf"),
            ):
                with open(path, "wb") as file:
                    file.write(b"test")
            with mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow._prepare_container_flow_database"
            ) as prepare, mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.connect_to_existing_database"
            ), mock.patch(
                "conflowgen.cli.spreadsheet.create_container_flow.ContainerFlowGenerationManager"
            ) as manager_class, mock.patch.object(
                ExportContainerFlowManager, "export"
            ):
                manager_class.return_value.container_flow_data_exists.return_value = False
                create_container_flow(spreadsheet_path, overwrite=False)

            prepare.assert_not_called()
            manager_class.return_value.generate.assert_called_once_with()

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

            def write_previews(file_path_without_ending, overwrite):
                events.append("previews")
                with open(file_path_without_ending + "_previews.pdf", "wb") as file:
                    file.write(b"previews")

            create_previews_pdf_mock.side_effect = write_previews
            create_analyses_pdf_mock.side_effect = (
                lambda *_args, **_kwargs: events.append("analyses")
            )
            create_previews(
                spreadsheet_path,
                spreadsheet_path.split('.')[0] + "_previews.pdf",
                overwrite=False
            )
            create_container_flow(
                spreadsheet_path,
                spreadsheet_path.split('.')[0],
                overwrite=False,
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
                "conflowgen.cli.spreadsheet.create_container_flow.create_new_sqlite_database"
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
