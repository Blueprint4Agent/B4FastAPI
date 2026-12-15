from app.common.transaction import Transactions
from app.common.usecase import errors
from app.injection import inject
from app.usecases.contracts.inbox import InboxItem, InboxPage, InboxSummary

from .deliver import Deliver, Input as DeliveryInput
from .get_summary import GetSummary, Input as SummaryInput
from .list_items import Input as ListInput, ListItems
from .read_all import Input as ReadAllInput, ReadAll
from .read_item import Input as ReadInput, ReadItem
from .update_selected import Input as SelectionInput, UpdateSelected


@inject
async def list_items(
    user_id: int,
    page: int,
    page_size: int,
    unread_only: bool,
    *,
    operation: ListItems,
    transactions: Transactions,
) -> InboxPage:
    result = await transactions.execute(operation, ListInput(user_id, page, page_size, unread_only))
    return InboxPage.model_validate(result, from_attributes=True)


@inject
async def summary(
    user_id: int, *, operation: GetSummary, transactions: Transactions
) -> InboxSummary:
    result = await transactions.execute(operation, SummaryInput(user_id))
    return InboxSummary.model_validate(result.summary, from_attributes=True)


@errors("INBOX_NOT_FOUND")
@inject
async def read(
    user_id: int,
    notification_id: int,
    *,
    operation: ReadItem,
    transactions: Transactions,
) -> InboxItem:
    result = await transactions.execute(operation, ReadInput(user_id, notification_id))
    return InboxItem.model_validate(result.item)


@inject
async def read_all(
    user_id: int,
    through_id: int,
    *,
    operation: ReadAll,
    transactions: Transactions,
) -> InboxSummary:
    result = await transactions.execute(operation, ReadAllInput(user_id, through_id))
    return InboxSummary.model_validate(result.summary, from_attributes=True)


@inject
async def update_selected(
    user_id: int,
    notification_ids: list[int],
    *,
    remove: bool,
    operation: UpdateSelected,
    transactions: Transactions,
) -> InboxSummary:
    data = SelectionInput(user_id, tuple(notification_ids), remove)
    result = await transactions.execute(operation, data)
    return InboxSummary.model_validate(result.summary, from_attributes=True)


@inject
async def deliver(
    *,
    key: str,
    user_id: int,
    kind: str,
    title: str,
    body: str,
    action_path: str,
    operation: Deliver,
) -> bool:
    result = await operation.execute(DeliveryInput(user_id, key, kind, title, body, action_path))
    return result.created
