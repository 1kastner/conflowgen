from __future__ import annotations

from peewee import (
    OP,
    Cast,
    Database,
    Expression,
    PostgresqlDatabase,
    SqliteDatabase,
    fn,
)

from conflowgen.application.repositories.random_seed_store_repository import (
    get_initialised_random_object,
)
from conflowgen.domain_models.base_model import database_proxy
from conflowgen.tools import get_convert_to_random_value

RANDOM_ORDER_SEED_ATTR = "_conflowgen_random_order_seed"
SQLITE_RANDOM_ORDER_SEED_NAME = "SqliteDatabaseConnection"
POSTGRES_RANDOM_ORDER_SEED_NAME = "PostgresDatabaseConnection"


def set_random_order_seed(db: Database, random_bits: int) -> None:
    """Set the seed used by random_order; on SQLite this also registers the UDF."""
    setattr(db, RANDOM_ORDER_SEED_ATTR, random_bits)
    if isinstance(db, SqliteDatabase):
        db.func("assign_random_value")(get_convert_to_random_value(random_bits))


def reload_random_order_seed(db: Database | None = None) -> None:
    """Reload the random_order seed from RandomSeedStore for the active database."""
    active_db = db if db is not None else database_proxy.obj
    if active_db is None:
        raise RuntimeError(
            "Cannot reload random_order seed without an active database."
        )
    if isinstance(active_db, SqliteDatabase):
        seed_name = SQLITE_RANDOM_ORDER_SEED_NAME
    elif isinstance(active_db, PostgresqlDatabase):
        seed_name = POSTGRES_RANDOM_ORDER_SEED_NAME
    else:
        raise TypeError(
            f"Unsupported database type for random_order: {type(active_db).__name__}"
        )
    random_bits = get_initialised_random_object(seed_name).getrandbits(100)
    set_random_order_seed(active_db, random_bits)


def random_order(column):
    """Return a deterministic pseudo-random ordering expression for the active database."""
    db = database_proxy.obj
    if db is None:
        raise RuntimeError("Cannot build random_order expression without an active database.")
    if isinstance(db, SqliteDatabase):
        return fn.assign_random_value(column)
    seed = getattr(db, RANDOM_ORDER_SEED_ATTR, 0)
    return fn.md5(Expression(f"{seed}:", OP.CONCAT, Cast(column, "text")))
