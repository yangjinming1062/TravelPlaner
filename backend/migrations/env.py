from alembic import context
from sqlalchemy import create_engine, pool

from backend.common.model import ModelBase
from backend.config import load_settings
from backend.modules.planning.models import PlanningTask
from backend.modules.user.models import PasswordReset, User

settings = load_settings()
metadata = ModelBase.metadata
assert all(model.__table__.metadata is metadata for model in (User, PasswordReset, PlanningTask))

if context.is_offline_mode():
    context.configure(
        url=settings.db_uri,
        target_metadata=metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(settings.db_uri, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
