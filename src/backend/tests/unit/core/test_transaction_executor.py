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
        sessions = []

        class Operation(BaseUseCase[BaseInput, BaseOutput]):
            @transactional
            async def execute(self, data):
                db = executor.current_session()
                sessions.append(db)
                await barrier.wait()
                assert db is executor.current_session()
                assert db.in_transaction()
                return BaseOutput()

            async def after_commit(self, data, result):
                with pytest.raises(LookupError):
                    executor.current_session()
                completed.append(self)

        executor = TransactionExecutor(database.session)
        try:
            await asyncio.gather(
                executor.execute(Operation(), BaseInput()),
                executor.execute(Operation(), BaseInput()),
            )
            assert len(completed) == 2
            assert sessions[0] is not sessions[1]
            assert all(not session.in_transaction() for session in sessions)
        finally:
            await database.close()

    asyncio.run(scenario())


def test_missing_transaction_declaration_stops_execution():
    async def scenario():
        database = Database(DatabaseConfig.from_url("sqlite+aiosqlite:///:memory:"))

        class Undeclared(BaseUseCase[BaseInput, BaseOutput]):
            async def execute(self, data):
                raise AssertionError("Unexpected execution")

        try:
            with pytest.raises(TypeError, match="Missing @transactional"):
                await TransactionExecutor(database.session).execute(Undeclared(), BaseInput())
        finally:
            await database.close()

    asyncio.run(scenario())


def test_failed_operation_releases_session_without_post_commit_work():
    async def scenario():
        database = Database(DatabaseConfig.from_url("sqlite+aiosqlite:///:memory:"))
        executor = TransactionExecutor(database.session)

        class FailingOperation(BaseUseCase[BaseInput, BaseOutput]):
            @transactional
            async def execute(self, data):
                assert executor.current_session().in_transaction()
                raise ValueError("rollback")

            async def after_commit(self, data, result):
                pytest.fail("Failed operation reached after_commit")

        try:
            with pytest.raises(ValueError, match="rollback"):
                await executor.execute(FailingOperation(), BaseInput())
            with pytest.raises(LookupError):
                executor.current_session()
        finally:
            await database.close()

    asyncio.run(scenario())
