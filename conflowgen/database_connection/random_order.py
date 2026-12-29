from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from peewee import OP, Cast, Database, Expression, SqliteDatabase, fn

from conflowgen.domain_models.base_model import database_proxy
from conflowgen.tools import get_convert_to_random_value

RANDOM_ORDER_SEED_ATTR = "_conflowgen_random_order_seed"


def set_random_order_seed(db: Database, random_bits: int) -> None:
    """Set the seed used by random_order; on SQLite this also registers the UDF."""
    setattr(db, RANDOM_ORDER_SEED_ATTR, random_bits)
    if isinstance(db, SqliteDatabase):
        db.func("assign_random_value")(get_convert_to_random_value(random_bits))


@contextmanager
def overridden_random_order_seed(random_bits: int | None) -> Iterator[None]:
    """Temporarily replace the seed used by random_order. Passing None keeps the current seed."""
    db = database_proxy.obj
    if random_bits is None or db is None:
        yield
        return
    previous_random_bits = getattr(db, RANDOM_ORDER_SEED_ATTR, None)
    set_random_order_seed(db, random_bits)
    try:
        yield
    finally:
        if previous_random_bits is not None:
            set_random_order_seed(db, previous_random_bits)


def random_order(column):
    """Return a deterministic pseudo-random ordering expression for the active database."""
    db = database_proxy.obj
    if db is None:
        raise RuntimeError("Cannot build random_order expression without an active database.")
    if isinstance(db, SqliteDatabase):
        return fn.assign_random_value(column)
    seed = getattr(db, RANDOM_ORDER_SEED_ATTR, 0)
    return fn.md5(Expression(f"{seed}:", OP.CONCAT, Cast(column, "text")))
