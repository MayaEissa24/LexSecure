"""Alembic setup: uses the same tables and DATABASE_URL as the app."""

from alembic import context

from database import models  # noqa: F401  (loads the tables)
from database.connection import Base, get_engine

if context.is_offline_mode():
    context.configure(
        dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
