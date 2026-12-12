from sqlalchemy.ext.asyncio import AsyncSession

from app.common.transaction import is_transactional
from app.common.usecase import BaseUseCase, InputT, OutputT


class TransactionExecutor:
    def __init__(self, db: AsyncSession):
        self._db = db

    async def run(self, operation: BaseUseCase[InputT, OutputT], data: InputT) -> OutputT:
        if not is_transactional(operation.execute):
            raise TypeError("Missing @transactional declaration")
        async with self._db.begin():
            result = await operation.execute(data)
        await operation.after_commit(data, result)
        return result
