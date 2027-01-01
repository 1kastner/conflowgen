from __future__ import annotations

import datetime

from peewee import BigIntegerField, CharField, DateTimeField

from conflowgen.domain_models.base_model import BaseModel


class TableModification(BaseModel):
    """The most recent write and generation revision for each input table."""

    table_name: str = CharField(primary_key=True)
    last_modified: datetime.datetime | None = DateTimeField(null=True)
    revision: int = BigIntegerField(default=0)
    generated_revision: int | None = BigIntegerField(null=True)
    generated_at: datetime.datetime | None = DateTimeField(null=True)
