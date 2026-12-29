import unittest
from unittest import mock

from conflowgen.api.export_container_flow_manager import ExportContainerFlowManager
from conflowgen.application.data_types.export_file_format import ExportFileFormat


class TestExportContainerFlowManager(unittest.TestCase):
    def setUp(self):
        self.manager = ExportContainerFlowManager()
        self.manager.service = mock.Mock()
        self.manager.service.export.return_value = "/exports/scenario"

    def test_export_defaults_to_csv_and_returns_service_path(self):
        result = self.manager.export("scenario")

        self.manager.service.export.assert_called_once_with(
            folder_name="scenario",
            path_to_export_folder=None,
            file_format=ExportFileFormat.csv,
            overwrite=False,
        )
        self.assertEqual(result, "/exports/scenario")

    def test_export_forwards_explicit_options(self):
        result = self.manager.export(
            "scenario",
            path_to_export_folder="/exports",
            file_format=ExportFileFormat.xlsx,
            overwrite=True,
        )

        self.manager.service.export.assert_called_once_with(
            folder_name="scenario",
            path_to_export_folder="/exports",
            file_format=ExportFileFormat.xlsx,
            overwrite=True,
        )
        self.assertEqual(result, "/exports/scenario")
