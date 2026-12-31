from __future__ import annotations

import enum
import logging
import os
from functools import lru_cache
from typing import Any, ClassVar

import numpy as np
import pandas as pd
import peewee
import yaml

# noinspection PyProtectedMember
from peewee import ModelSelect

from conflowgen.application.data_types.export_file_format import ExportFileFormat
from conflowgen.application.models.container_flow_generation_properties import (
    ContainerFlowGenerationProperties,
)
from conflowgen.domain_models.arrival_information import (
    TruckArrivalInformationForDelivery,
    TruckArrivalInformationForPickup,
)
from conflowgen.domain_models.base_model import BaseModel
from conflowgen.domain_models.container import Container
from conflowgen.domain_models.data_types.container_length import ContainerLength
from conflowgen.domain_models.data_types.mode_of_transport import ModeOfTransport
from conflowgen.domain_models.data_types.storage_requirement import StorageRequirement
from conflowgen.domain_models.large_vehicle_schedule import Destination
from conflowgen.domain_models.vehicle import (
    AbstractLargeScheduledVehicle,
    Barge,
    DeepSeaVessel,
    Feeder,
    LargeScheduledVehicle,
    Train,
    Truck,
)

EXPORTS_DEFAULT_DIR = os.path.join(
    os.path.dirname(os.path.realpath(__file__)), os.pardir, os.pardir, "data", "exports"
)


class ExportOnlyAllowedToNotExistingFolderException(Exception):
    """Raised when the export target folder already exists (export requires a new folder)."""


class CastingException(Exception):
    """Raised when a value cannot be cast to the expected type during export."""


class ExportContainerFlowService:
    logger = logging.getLogger("conflowgen")

    @classmethod
    @lru_cache(5)
    def debug_once(cls, msg: str):
        cls.logger.debug(msg)

    @classmethod
    def _save_as_csv(cls, df: pd.DataFrame, file_name: str) -> None:
        assert file_name.endswith(".csv")
        # noinspection PyTypeChecker
        df.to_csv(file_name)

    @classmethod
    def _save_as_xls(cls, df: pd.DataFrame, file_name: str):
        assert file_name.endswith(".xls")
        df.to_excel(file_name)

    @classmethod
    def _save_as_xlsx(cls, df: pd.DataFrame, file_name: str):
        assert file_name.endswith(".xlsx")
        df.to_excel(file_name)

    enums_to_convert = (ContainerLength, StorageRequirement, ModeOfTransport)

    # For a row, this foreign key is resolved and leads to a flat representation.
    foreign_keys_to_resolve: ClassVar[
        dict[type[peewee.Model], dict[str, Any]]
    ] = {
        # Each of barge, feeder, deep sea vessel, and train are treated equally
        **{
            AbstractLargeScheduledVehicle.map_mode_of_transport_to_class(
                mode_of_transport
            ): {"large_scheduled_vehicle": LargeScheduledVehicle}
            for mode_of_transport in ModeOfTransport.get_scheduled_vehicles()
        },
        Truck: {
            "truck_arrival_information_for_delivery": TruckArrivalInformationForDelivery,
            "truck_arrival_information_for_pickup": TruckArrivalInformationForPickup,
        },
        Container: {"destination": Destination},
    }

    # For each row, these column names are dropped, e.g., because the information is irrelevant for further processing,
    # e.g., because it is a foreign key that is already resolved.
    columns_to_drop: ClassVar[dict[type[peewee.Model], list[str]]] = {
        Truck: [
            "truck_arrival_information_for_delivery",  # it is already joined, so only the key would remain
            "truck_arrival_information_for_pickup",  # it is already joined, so only the key would remain
            "planned_container_pickup_time_prior_berthing",  # this is a feature awaiting implementation
            "planned_container_pickup_time_after_initial_storage",  # this is a feature awaiting implementation
            "planned_container_delivery_time_at_window_start",  # this is a feature awaiting implementation
        ],
        Container: [
            "destination",  # it is already joined, so only the key would remain
            "cached_arrival_time",  # This should be looked up at the vehicle that delivers the container
            "cached_departure_time",  # This should be looked up at the vehicle that picks up the container
        ],
        LargeScheduledVehicle: [
            "schedule",  # it is already joined, so only the key would remain
            "scheduled_arrival",  # this is a feature awaiting implementation (diff realized / scheduled arrival)
            "port_call_cancelled",  # this is a feature awaiting implementation
            "capacity_exhausted_while_determining_onward_transportation",  # an internal value for debugging
            "capacity_exhausted_while_allocating_space_for_export_containers",  # an internal value for debugging
        ],
        Destination: [
            "fraction",  # unnecessary knowledge
            "belongs_to_schedule",  # it is already joined, so only the key would remain
        ],
    }

    columns_to_rename: ClassVar[dict[type[peewee.Model], dict[str, str]]] = {
        Container: {
            "sequence_id": "destination_sequence_id",  # it is already joined, so only the key would remain
            "delivered_by_large_scheduled_vehicle": "delivered_by_vehicle",
            "picked_up_by_large_scheduled_vehicle": "picked_up_by_vehicle",
        },
        **{
            AbstractLargeScheduledVehicle.map_mode_of_transport_to_class(
                mode_of_transport
            ): {"large_scheduled_vehicle": "id"}
            for mode_of_transport in ModeOfTransport.get_scheduled_vehicles()
        },
    }

    large_schedule_vehicles_as_subtype: ClassVar[dict[str, type[BaseModel]]] = {
        "deep_sea_vessels": DeepSeaVessel,
        "feeders": Feeder,
        "barges": Barge,
        "trains": Train,
    }

    def __init__(self):
        self.save_as_file_format_mapping = {
            ExportFileFormat.csv: self._save_as_csv,
            ExportFileFormat.xls: self._save_as_xls,
            ExportFileFormat.xlsx: self._save_as_xlsx,
        }

    @classmethod
    def _convert_table_to_pandas_dataframe(
        cls, model: type[BaseModel] | ModelSelect, resolved_column: str | None = None
    ) -> pd.DataFrame:

        if resolved_column is not None:
            cls.debug_once(
                f"This is a nested call to resolve the column '{resolved_column}'"
            )

        # extract data from sql database
        data = list(model.select().dicts())

        if isinstance(model, ModelSelect):
            model = model.model

        foreign_keys_to_resolve = {}
        if model in cls.foreign_keys_to_resolve:
            foreign_keys_to_resolve = cls.foreign_keys_to_resolve[model]

        # resolve some foreign keys
        for i, row in enumerate(data):
            for column, value in list(row.items()):
                if (
                    column not in foreign_keys_to_resolve
                ):  # This is not a foreign key to resolve
                    continue
                if (
                    value is None
                ):  # The foreign key points to nothing, thus no resolution
                    continue
                cls.debug_once(f"Resolving column {column} of model {model}...")
                model_of_column = foreign_keys_to_resolve[column]
                nested_model_select = model_of_column.select().where(
                    model_of_column.id == value
                )
                nested_df = cls._convert_table_to_pandas_dataframe(
                    nested_model_select, resolved_column=column
                )  # Recursively resolve the relationship
                assert len(nested_df) == 1, (
                    "Only 1:1 relationships between tables are supported"
                )
                nested_values = nested_df.iloc[0]
                for nested_column in nested_df.columns:
                    assert nested_column not in row, (
                        "Do not accidentally overwrite a column by a nested column"
                    )
                    data[i][nested_column] = nested_values[nested_column]

        # convert enums to their value
        for i, row in enumerate(data):
            for column, value in row.items():
                if isinstance(value, cls.enums_to_convert):
                    value: enum.Enum
                    data[i][column] = value.value

        df_table = pd.DataFrame(data)

        # remove any columns that have been (accidentally) inserted, e.g. by resolving foreign keys.
        if model in cls.columns_to_drop:
            columns_to_drop = cls.columns_to_drop[model]
            if not set(columns_to_drop).issubset(set(df_table.columns)):
                missing_columns = set(columns_to_drop) - set(df_table.columns)
                cls.debug_once(
                    f"These columns are listed to be deleted but are missing: {missing_columns}"
                )
                columns_to_drop = set(df_table.columns).intersection(
                    set(columns_to_drop)
                )
            try:
                df_table.drop(columns=columns_to_drop, inplace=True)
            except KeyError as error:
                raise RuntimeError(
                    f"Encountered an exception while dropping columns {columns_to_drop} from model "
                    f"{model} and the current table columns {df_table.columns}."
                ) from error

        if model in cls.columns_to_rename:
            column_translation_for_model = cls.columns_to_rename[model]
            columns_to_introduce_for_model = column_translation_for_model.values()
            overwritten_columns = set(columns_to_introduce_for_model).intersection(
                set(df_table.columns)
            )
            if overwritten_columns:
                df_table.drop(columns=overwritten_columns, inplace=True)
            df_table.rename(columns=column_translation_for_model, inplace=True)

        # use SQL id instead of newly created pandas id if present
        if len(data) > 0:
            if "id" not in df_table.columns:
                raise RuntimeError(
                    f"No column 'id' present for '{model}', just {df_table.columns}"
                )
            df_table.set_index("id", drop=True, inplace=True)

        # use nullable int instead of float (currently we don't use any floats in the whole application)
        for column in df_table.columns:
            if df_table[column].dtype == np.float64:
                try:
                    df_table[column] = df_table[column].astype("Int64")
                except TypeError as error:
                    raise CastingException(
                        f"Column '{column}' for model '{model.model}' could not be casted from float64 to Int64"
                    ) from error

        return df_table

    @classmethod
    def _convert_sql_database_to_pandas_dataframe(cls) -> dict[str, pd.DataFrame]:

        df_container = cls._convert_table_to_pandas_dataframe(Container)
        result = {
            "containers": df_container,
        }

        for (
            vehicle_type_name,
            large_schedule_vehicle_as_subtype,
        ) in cls.large_schedule_vehicles_as_subtype.items():
            cls.logger.debug(
                "Gathering data for generating the '%s' table...",
                vehicle_type_name,
            )
            df = cls._convert_table_to_pandas_dataframe(
                large_schedule_vehicle_as_subtype
            )
            if len(df) == 0:
                cls.logger.info(
                    "No content found for the %s table, the file will be empty.",
                    vehicle_type_name,
                )
            result[vehicle_type_name] = df

        df_trucks = cls._convert_table_to_pandas_dataframe(Truck)
        result["trucks"] = df_trucks
        return result

    @classmethod
    def _get_metadata_of_model(
        cls,
        model: type[peewee.Model],
        metadata: dict | None = None,
        single: bool = False,
        resolve: bool = True,
    ) -> dict:
        if metadata is None:
            metadata = {}
        for field in model._meta.sorted_fields:  # pylint: disable=protected-access
            if (
                not field.help_text
            ):  # if there is no help text, we have no metadata to add
                continue

            if (
                model in cls.columns_to_drop
            ):  # if model has columns to drop in the first place...
                if (
                    field.name in cls.columns_to_drop[model]
                ):  # ...and the column is to be dropped...
                    continue  # ...then don't include it into the metadata (as it has been dropped).

            field_name = field.name
            if (
                model in cls.columns_to_rename
            ):  # if model has columns to rename in the first place...
                if (
                    field_name in cls.columns_to_rename[model]
                ):  # ...and the column name is to be renamed...
                    field_name = cls.columns_to_rename[model][
                        field.name
                    ]  # ...then re-set the field name.

            # if nested
            if isinstance(field, peewee.ForeignKeyField) and resolve:
                cls._get_metadata_of_model(field.rel_model, metadata)
            else:  # actually enter metadata
                if single:  # if single entry in table, then it can also be spelled out
                    metadata[field_name] = {
                        "Explanation": field.help_text,
                        "Value": getattr(model.get_or_none(), field.name),
                    }
                else:  # default case: several entries per table
                    metadata[field_name] = field.help_text

        return metadata

    @classmethod
    def _get_metadata(cls) -> dict[str, dict]:
        metadata = {
            "general": cls._get_metadata_of_model(
                ContainerFlowGenerationProperties, single=True
            ),
            "container": cls._get_metadata_of_model(Container, resolve=False),
        }
        for (
            vehicle_type_name,
            large_schedule_vehicle_as_subtype,
        ) in cls.large_schedule_vehicles_as_subtype.items():
            metadata[vehicle_type_name] = cls._get_metadata_of_model(
                large_schedule_vehicle_as_subtype
            )
        return metadata

    def export(
        self,
        folder_name: str,
        path_to_export_folder: str | None,
        file_format: ExportFileFormat,
        overwrite: bool,
    ) -> str:

        if path_to_export_folder is None:
            path_to_export_folder = EXPORTS_DEFAULT_DIR

        if not os.path.isdir(path_to_export_folder):
            self.logger.info("Creating export folder %s", path_to_export_folder)
            os.makedirs(path_to_export_folder, exist_ok=True)
        else:
            self.logger.info("Using existing export folder at %s", path_to_export_folder)

        path_to_target_folder = os.path.join(path_to_export_folder, folder_name)
        if os.path.isdir(path_to_target_folder):
            if overwrite:
                self.logger.info(
                    "The folder %s already exists, potentially overwriting files.",
                    path_to_target_folder,
                )
            else:
                raise ExportOnlyAllowedToNotExistingFolderException(
                    path_to_target_folder
                )
        else:
            self.logger.info("Creating folder at %s", path_to_target_folder)
            os.mkdir(path_to_target_folder)

        file_format_str_repr = str(file_format.value)
        self.logger.info(
            "Converting SQL database into file format '.%s'",
            file_format_str_repr,
        )
        dfs = self._convert_sql_database_to_pandas_dataframe()
        for file_name, df in dfs.items():
            full_file_name = file_name + "." + file_format_str_repr
            path_to_file = os.path.join(path_to_target_folder, full_file_name)
            self.logger.debug("Saving file %s", full_file_name)
            # noinspection PyArgumentList
            self.save_as_file_format_mapping[file_format](df, path_to_file)

        self._save_metadata(path_to_target_folder)
        self.logger.debug("Saving file metadata.yaml")

        self.logger.info("Export has finished successfully.")
        return path_to_target_folder

    @classmethod
    def _save_metadata(cls, path_to_target_folder: str):
        path_to_metadata_file = os.path.join(path_to_target_folder, "metadata.yaml")
        with open(path_to_metadata_file, "w", encoding="utf-8") as f:
            metadata = cls._get_metadata()
            yaml.dump(metadata, f)
