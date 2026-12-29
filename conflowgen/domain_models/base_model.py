"""
Stores the database connection
"""

from peewee import DatabaseProxy, Model

database_proxy = DatabaseProxy()


class BaseModel(Model):
    """A base model bound to the currently active database connection proxy."""

    class Meta:
        database = database_proxy
