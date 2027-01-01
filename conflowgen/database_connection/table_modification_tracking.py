from __future__ import annotations

from peewee import Database, PostgresqlDatabase, SqliteDatabase

from conflowgen.application.models.table_modification import TableModification

POSTGRES_TRACKING_FUNCTION = "conflowgen_track_table_modification"


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _install_sqlite_triggers(database: SqliteDatabase, table_names: tuple[str, ...]) -> None:
    tracking_table = _quote(TableModification._meta.table_name)  # pylint: disable=protected-access,no-member
    for table in table_names:
        # The table names are taken from the ConFlowGen model definitions, never user input.
        table_literal = "'" + table.replace("'", "''") + "'"
        for operation in ("INSERT", "UPDATE", "DELETE"):
            trigger = _quote(f"conflowgen_track_{table}_{operation.lower()}")
            database.execute_sql(f"""
                CREATE TRIGGER {trigger} AFTER {operation} ON {_quote(table)}
                BEGIN
                    UPDATE {tracking_table}
                    SET revision = revision + 1,
                        last_modified = STRFTIME('%Y-%m-%d %H:%M:%f', 'now')
                    WHERE table_name = {table_literal};
                END
            """)


def _install_postgres_triggers(database: PostgresqlDatabase, table_names: tuple[str, ...]) -> None:
    # pylint: disable=protected-access,no-member
    schema = _quote(TableModification._meta.schema or "public")
    tracking_table = f"{schema}.{_quote(TableModification._meta.table_name)}"
    function = f"{schema}.{_quote(POSTGRES_TRACKING_FUNCTION)}"
    # Qualify the table and function since callers may have a different search_path.
    database.execute_sql(f"""
        CREATE OR REPLACE FUNCTION {function}() RETURNS trigger AS $$
        BEGIN
            UPDATE {tracking_table}
            SET revision = revision + 1,
                last_modified = clock_timestamp() AT TIME ZONE 'UTC'
            WHERE table_name = TG_TABLE_NAME;
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql
    """)
    for table in table_names:
        database.execute_sql(f"""
            CREATE TRIGGER conflowgen_track_modification
            AFTER INSERT OR UPDATE OR DELETE OR TRUNCATE ON {schema}.{_quote(table)}
            FOR EACH STATEMENT EXECUTE FUNCTION {function}()
        """)


def install_table_modification_tracking(database: Database, table_names: tuple[str, ...]) -> None:
    """Install tracking in a fresh or legacy scenario without changing its input data."""
    if TableModification.table_exists():
        return
    with database.atomic():
        database.create_tables([TableModification])
        TableModification.insert_many(
            [{"table_name": table, "revision": 0} for table in table_names]
        ).execute()
        if isinstance(database, SqliteDatabase):
            _install_sqlite_triggers(database, table_names)
        elif isinstance(database, PostgresqlDatabase):
            _install_postgres_triggers(database, table_names)
        else:
            raise NotImplementedError(f"Unsupported database: {type(database).__name__}")
