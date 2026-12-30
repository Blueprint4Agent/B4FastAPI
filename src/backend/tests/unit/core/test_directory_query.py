import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import SQLAlchemyError

from app.queries.user.directory.infrastructure.repository import SqlUserDirectoryQueryRepository
from app.queries.user.directory.interface import UserDirectoryQueryFailed


def test_directory_query_translates_database_failures():
    error = SQLAlchemyError("internal failure")
    db = AsyncMock()
    db.execute.side_effect = error
    query = SqlUserDirectoryQueryRepository(lambda: db)

    with pytest.raises(UserDirectoryQueryFailed) as failure:
        asyncio.run(query.list_users(page=1, page_size=20, search="", role=None, is_active=None))
    assert failure.value.code == "ADMIN_USERS_FAILED"
    assert failure.value.__cause__ is error


@pytest.mark.parametrize("dialect", [sqlite.dialect(), postgresql.dialect()])
def test_directory_queries_select_only_public_login_data(dialect):
    counts = Mock()
    counts.mappings.return_value.one.return_value = {"total": 0, "total_users": 0}
    db = AsyncMock()
    db.execute.side_effect = [counts, []]
    query = SqlUserDirectoryQueryRepository(lambda: db)

    asyncio.run(query.list_users(page=2, page_size=20, search="100%", role="user", is_active=True))

    assert db.execute.await_count == 2
    for call in db.execute.await_args_list:
        statement = call.args[0]
        assert statement.is_select
        sql = str(statement.compile(dialect=dialect))
        for private in ("identifier", "last_login_ip", "last_login_user_agent", "profile_photo"):
            assert private not in sql
