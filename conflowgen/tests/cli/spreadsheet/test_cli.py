import sys
import unittest
from unittest import mock

from conflowgen.cli.spreadsheet import command_line_interface


class TestCommandLineInterface(unittest.TestCase):
    @mock.patch("conflowgen.cli.spreadsheet.create_input_spreadsheet")
    def test_dispatches_input_spreadsheet_action(self, create_input_spreadsheet):
        relative_path = "input.xlsx"
        with mock.patch.object(
            sys,
            "argv",
            ["conflowgen", "create_input_spreadsheet", relative_path],
        ):
            command_line_interface()

        create_input_spreadsheet.assert_called_once_with(relative_path, False)

    @mock.patch("conflowgen.cli.spreadsheet.create_previews")
    def test_dispatches_previews_action(self, create_previews):
        relative_path = "input.xlsx"
        with mock.patch.object(
            sys,
            "argv",
            ["conflowgen", "create_previews", relative_path, "--overwrite"],
        ):
            command_line_interface()

        create_previews.assert_called_once_with(relative_path, True)

    @mock.patch("conflowgen.cli.spreadsheet.create_reports")
    def test_dispatches_reports_action(self, create_reports):
        relative_path = "input.sqlite"
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_reports",
                relative_path,
                "--report",
                "previews",
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_reports.assert_called_once_with(relative_path, "previews", True)

    @mock.patch("conflowgen.cli.spreadsheet.create_reports")
    def test_dispatches_postgresql_reports_action(self, create_reports):
        url = "postgresql://localhost/conflowgen#demo_poc"
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_reports",
                url,
                "--report",
                "analyses",
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_reports.assert_called_once_with(url, "analyses", True)

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow")
    def test_dispatches_container_flow_action_with_reports(
        self, create_container_flow
    ):
        relative_path = "input.xlsx"
        with mock.patch.object(
            sys,
            "argv",
            ["conflowgen", "create_container_flow", relative_path, "--reports"],
        ):
            command_line_interface()

        create_container_flow.assert_called_once_with(relative_path, False, True)

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow")
    def test_dispatches_container_flow_action_with_overwrite(
        self, create_container_flow
    ):
        relative_path = "input.xlsx"
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_container_flow",
                relative_path,
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_container_flow.assert_called_once_with(relative_path, True, False)
