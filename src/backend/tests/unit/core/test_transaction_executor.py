import asyncio
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.common.exceptions import DomainError
from app.common.usecase import BaseInput, BaseOutput, BaseUseCase
from app.infrastructure.database import provider
from app.infrastructure.database.config import DatabaseConfig
from app.infrastructure.database.session import Database
from app.injection import transactional


@asynccontextmanager
async def isolated_database(monkeypatch):
    db = Database(DatabaseConfig.from_url("sqlite+aiosqlite:///:memory:"))
    monkeypatch.setattr(provider, "get_database", lambda: db)
    try:
        async with db.engine.begin() as connection:
            await connection.execute(text("CREATE TABLE items (id INTEGER PRIMARY KEY)"))
        yield db
    finally:
        await db.close()


async def item_count(db):
    async with db.session() as session:
        return await session.scalar(text("SELECT count(*) FROM items"))


def test_concurrent_operations_get_independent_sessions_and_post_commit_hooks(monkeypatch):
    async def scenario():
        barrier = asyncio.Barrier(2)
        completed = []
        sessions = []
        current = provider.provide_current_session()

        class Operation(BaseUseCase[BaseInput, BaseOutput]):
            @transactional
            async def execute(self, data):
                db = current()
                sessions.append(db)
                await barrier.wait()
                assert db is current()
                assert db.in_transaction()
                return BaseOutput()

            async def after_commit(self, data, result):
                with pytest.raises(LookupError):
                    current()
                completed.append(self)

        async with isolated_database(monkeypatch):
            operations = [Operation(), Operation()]
            await asyncio.gather(*(op.execute(data=BaseInput()) for op in operations))
            assert set(completed) == set(operations)
            assert len(completed) == len(sessions) == 2
            assert sessions[0] is not sessions[1]
            assert all(not session.in_transaction() for session in sessions)

    asyncio.run(scenario())


def test_failed_operation_releases_session_without_post_commit_work(monkeypatch):
    async def scenario():
        current = provider.provide_current_session()

        class FailingOperation(BaseUseCase[BaseInput, BaseOutput]):
            @transactional
            async def execute(self, data):
                await current().execute(text("INSERT INTO items VALUES (1)"))
                raise ValueError("rollback")

            async def after_commit(self, data, result):
                pytest.fail("Failed operation reached after_commit")

        async with isolated_database(monkeypatch) as db:
            with pytest.raises(ValueError, match="rollback"):
                await FailingOperation().execute(BaseInput())
            with pytest.raises(LookupError):
                current()
            assert await item_count(db) == 0

    asyncio.run(scenario())


def test_commit_failure_maps_integrity_error_and_skips_hook(monkeypatch):
    class Conflict(DomainError):
        code = "CONFLICT"

    class Operation(BaseUseCase[BaseInput, BaseOutput]):
        @transactional(integrity_error=Conflict)
        async def execute(self, data):
            session = provider.provide_current_session()()
            await session.execute(text("INSERT INTO children VALUES (42)"))
            return BaseOutput()

        async def after_commit(self, data, result):
            pytest.fail("Failed commit reached after_commit")

    async def scenario():
        async with isolated_database(monkeypatch) as db:
            async with db.engine.begin() as connection:
                await connection.execute(
                    text(
                        "CREATE TABLE children (parent INTEGER REFERENCES items(id) "
                        "DEFERRABLE INITIALLY DEFERRED)"
                    )
                )
            with pytest.raises(Conflict) as error:
                await Operation().execute(BaseInput())
            assert isinstance(error.value.__cause__, IntegrityError)
            with pytest.raises(LookupError):
                provider.provide_current_session()()

    asyncio.run(scenario())


def test_hook_failure_propagates_without_reverting_committed_data(monkeypatch):
    async def scenario():
        current = provider.provide_current_session()
        data, result = BaseInput(), BaseOutput()

        class Operation(BaseUseCase[BaseInput, BaseOutput]):
            @transactional
            async def execute(self, data):
                await current().execute(text("INSERT INTO items VALUES (1)"))
                return result

            async def after_commit(self, request, output):
                assert request is data and output is result
                with pytest.raises(LookupError):
                    current()
                assert await item_count(db) == 1
                raise RuntimeError("delivery failed")

        async with isolated_database(monkeypatch) as db:
            with pytest.raises(RuntimeError, match="delivery failed"):
                await Operation().execute(data)
            assert await item_count(db) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("skip", [False, True])
def test_preflight_runs_once_before_session_and_can_skip_transaction(monkeypatch, skip):
    events = []
    current = provider.provide_current_session()
    output = BaseOutput()

    class Operation(BaseUseCase[BaseInput, BaseOutput]):
        def before_execute(self, data):
            with pytest.raises(LookupError):
                current()
            events.append("guard")
            return output if skip else None

        @transactional
        async def execute(self, data):
            assert current().in_transaction()
            events.append("execute")
            return output

        async def after_commit(self, data, result):
            events.append("after_commit")

    async def scenario():
        async with isolated_database(monkeypatch):
            assert await Operation().execute(BaseInput()) is output
            assert events == (["guard"] if skip else ["guard", "execute", "after_commit"])

    asyncio.run(scenario())
