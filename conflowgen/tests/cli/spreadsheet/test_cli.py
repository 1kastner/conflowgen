import sys
import unittest
from unittest import mock

from conflowgen.cli.spreadsheet import command_line_interface


class TestCommandLineInterface(unittest.TestCase):
    @mock.patch("conflowgen.cli.spreadsheet.create_input_spreadsheet")
    def test_dispatches_input_spreadsheet_action(self, create_input_spreadsheet):
        with mock.patch.object(
            sys,
            "argv",
            ["conflowgen", "create_input_spreadsheet", "input.xlsx"],
        ):
            command_line_interface()

        create_input_spreadsheet.assert_called_once_with("input.xlsx", False)

    @mock.patch("conflowgen.cli.spreadsheet.create_previews")
    def test_dispatches_previews_action(self, create_previews):
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_previews",
                "input.xlsx",
                "scenario.sqlite",
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_previews.assert_called_once_with(
            "input.xlsx", "scenario.sqlite", True
        )

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow")
    def test_dispatches_container_flow_action_with_analyses(
        self, create_container_flow
    ):
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_container_flow",
                "input.xlsx",
                "scenario.sqlite",
                "--analyses",
            ],
        ):
            command_line_interface()

        create_container_flow.assert_called_once_with(
            "input.xlsx", "scenario.sqlite", False, True
        )

    @mock.patch("conflowgen.cli.spreadsheet.create_container_flow")
    def test_dispatches_container_flow_action_with_overwrite(
        self, create_container_flow
    ):
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_container_flow",
                "input.xlsx",
                "scenario.sqlite",
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_container_flow.assert_called_once_with(
            "input.xlsx", "scenario.sqlite", True, False
        )

    @mock.patch("conflowgen.cli.spreadsheet.create_analyses")
    def test_dispatches_analyses_action(self, create_analyses):
        source = "input.xlsx"
        destination = "postgresql://localhost/conflowgen#demo_poc"
        with mock.patch.object(
            sys,
            "argv",
            [
                "conflowgen",
                "create_analyses",
                source,
                destination,
                "--overwrite",
            ],
        ):
            command_line_interface()

        create_analyses.assert_called_once_with(source, destination, True)

    @mock.patch("conflowgen.cli.spreadsheet.create_comparisons")
    def test_dispatches_comparisons_action(self, create_comparisons):
        with mock.patch.object(
            sys, "argv", ["conflowgen", "create_comparisons", "scenario.sqlite"]
        ):
            command_line_interface()

        create_comparisons.assert_called_once_with("scenario.sqlite", None, False)

    @mock.patch("conflowgen.cli.spreadsheet.create_comparisons")
    def test_dispatches_comparisons_with_destination_and_overwrite(self, create_comparisons):
        source = "postgresql://localhost/conflowgen#demo_poc"
        with mock.patch.object(
            sys, "argv", ["conflowgen", "create_comparisons", source, "reports/custom.pdf", "--overwrite"]
        ):
            command_line_interface()

        create_comparisons.assert_called_once_with(source, "reports/custom.pdf", True)

    def test_missing_destination_is_rejected(self):
        with mock.patch.object(
            sys,
            "argv",
            ["conflowgen", "create_previews", "input.xlsx"],
        ), self.assertRaises(SystemExit):
            command_line_interface()
