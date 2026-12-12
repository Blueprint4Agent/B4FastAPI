import asyncio

import pytest

from app.common.transaction import transactional
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.session import Database
from app.infrastructure.transaction import TransactionExecutor


def test_concurrent_operations_get_independent_sessions_and_post_commit_hooks():
    async def scenario():
        database = Database(DatabaseConfig.from_url("sqlite+aiosqlite:///:memory:"))
        barrier = asyncio.Barrier(2)
        completed = []

        class Operation(BaseUseCase[BaseInput, BaseOutput]):
            def __init__(self, db):
                self.db = db

            @transactional
            async def execute(self, data):
                await barrier.wait()
                assert self.db.in_transaction()
                return BaseOutput()

            async def after_commit(self, data, result):
                assert not self.db.in_transaction()
                completed.append(self.db)

        async def build(db):
            return Operation(db)

        executor = TransactionExecutor(database.session, build)
        try:
            await asyncio.gather(executor.execute(BaseInput()), executor.execute(BaseInput()))
            assert len(completed) == 2
            assert completed[0] is not completed[1]
        finally:
            await database.close()

    asyncio.run(scenario())


def test_missing_transaction_declaration_stops_execution():
    async def scenario():
        database = Database(DatabaseConfig.from_url("sqlite+aiosqlite:///:memory:"))

        class Undeclared(BaseUseCase[BaseInput, BaseOutput]):
            async def execute(self, data):
                raise AssertionError("Unexpected execution")

        async def build(db):
            return Undeclared()

        try:
            with pytest.raises(TypeError, match="Missing @transactional"):
                await TransactionExecutor(database.session, build).execute(BaseInput())
        finally:
            await database.close()

    asyncio.run(scenario())
