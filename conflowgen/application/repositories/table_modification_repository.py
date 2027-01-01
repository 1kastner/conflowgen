from __future__ import annotations

import datetime

from conflowgen.application.models.table_modification import TableModification
from conflowgen.database_connection.create_tables import INPUT_TABLE_NAMES
from conflowgen.domain_models.base_model import database_proxy


class TableModificationRepository:
    @staticmethod
    def _entries() -> dict[str, TableModification]:
        if not TableModification.table_exists():
            return {}
        return {entry.table_name: entry for entry in TableModification.select()}

    @staticmethod
    def begin_generation() -> dict[str, int]:
        """Invalidate the previous result and capture revisions before reading any inputs."""
        with database_proxy.atomic():
            TableModification.update(generated_revision=None, generated_at=None).execute()
            return {entry.table_name: entry.revision for entry in TableModification.select()}

    @staticmethod
    def finish_generation(revisions: dict[str, int]) -> None:
        """Record the input revisions captured at the start, not the current revisions."""
        generated_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        with database_proxy.atomic():
            for table, revision in revisions.items():
                TableModification.update(
                    generated_revision=revision, generated_at=generated_at
                ).where(TableModification.table_name == table).execute()

    @classmethod
    def get_modified_input_tables(cls) -> list[str]:
        entries = cls._entries()
        return sorted(
            table for table in INPUT_TABLE_NAMES
            if table not in entries or entries[table].revision != entries[table].generated_revision
        )

    @classmethod
    def get_input_table_last_modified(cls) -> dict[str, datetime.datetime | None]:
        entries = cls._entries()
        return {
            table: entries[table].last_modified if table in entries else None
            for table in sorted(INPUT_TABLE_NAMES)
        }

    @classmethod
    def get_last_successful_generation(cls) -> datetime.datetime | None:
        entries = cls._entries()
        timestamps = {entries[table].generated_at for table in INPUT_TABLE_NAMES if table in entries}
        if not all(table in entries for table in INPUT_TABLE_NAMES) or len(timestamps) != 1:
            return None
        return timestamps.pop()
