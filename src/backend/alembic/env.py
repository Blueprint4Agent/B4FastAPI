from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.config.runtime import database_config
from app.infrastructure.database.base import Base

# Ensure models are imported so Base.metadata includes every mapped table.
from app.modules.api_key.infrastructure.schema import APIKey  # noqa: F401
from app.modules.auth.credential.infrastructure.schema import Credential  # noqa: F401
from app.modules.auth.identity.infrastructure.schema import AuthIdentity  # noqa: F401
from app.modules.billing.checkout.infrastructure.schema import BillingCheckout  # noqa: F401
from app.modules.billing.common.infrastructure.schema import BillingCustomer  # noqa: F401
from app.modules.inquiry.infrastructure.schema import InquiryMessageRow, InquiryRow  # noqa: F401
from app.modules.notification.inbox.infrastructure.schema import InboxRow  # noqa: F401
from app.modules.notification.outbox.infrastructure.schema import NotificationRow  # noqa: F401
from app.modules.user.common.infrastructure.schema import User  # noqa: F401
from app.modules.user.directory.infrastructure.schema import RoleChangeAudit  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

database_url = database_config.DATABASE_URL
if not database_url:
    raise RuntimeError("DATABASE_URL is not configured.")

config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
