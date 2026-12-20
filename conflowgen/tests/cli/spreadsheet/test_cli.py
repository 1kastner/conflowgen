import os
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

        create_input_spreadsheet.assert_called_once_with(
            os.path.abspath(os.path.join(os.curdir, relative_path)),
            False,
        )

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

        create_container_flow.assert_called_once_with(
            os.path.abspath(os.path.join(os.curdir, relative_path)),
            True,
        )
