from app.bindings.inbox import inbox
from app.common.providers.database import transactions
from app.common.usecase import errors
from app.usecases.contracts.inbox import InboxItem, InboxPage, InboxSummary

from .deliver import Deliver, Input as DeliveryInput
from .get_summary import GetSummary, Input as SummaryInput
from .list_items import Input as ListInput, ListItems
from .read_all import Input as ReadAllInput, ReadAll
from .read_item import Input as ReadInput, ReadItem
from .update_selected import Input as SelectionInput, UpdateSelected


async def list_items(user_id: int, page: int, page_size: int, unread_only: bool) -> InboxPage:
    result = await transactions.execute(
        ListItems(inbox()), ListInput(user_id, page, page_size, unread_only)
    )
    return InboxPage.model_validate(result, from_attributes=True)


async def summary(user_id: int) -> InboxSummary:
    result = await transactions.execute(GetSummary(inbox()), SummaryInput(user_id))
    return InboxSummary.model_validate(result.summary, from_attributes=True)


@errors("INBOX_NOT_FOUND")
async def read(user_id: int, notification_id: int) -> InboxItem:
    result = await transactions.execute(ReadItem(inbox()), ReadInput(user_id, notification_id))
    return InboxItem.model_validate(result.item)


async def read_all(user_id: int, through_id: int) -> InboxSummary:
    result = await transactions.execute(ReadAll(inbox()), ReadAllInput(user_id, through_id))
    return InboxSummary.model_validate(result.summary, from_attributes=True)


async def update_selected(
    user_id: int, notification_ids: list[int], *, remove: bool
) -> InboxSummary:
    data = SelectionInput(user_id, tuple(notification_ids), remove)
    result = await transactions.execute(UpdateSelected(inbox()), data)
    return InboxSummary.model_validate(result.summary, from_attributes=True)


async def deliver(
    *, key: str, user_id: int, kind: str, title: str, body: str, action_path: str
) -> bool:
    result = await Deliver(inbox()).execute(
        DeliveryInput(user_id, key, kind, title, body, action_path)
    )
    return result.created


async def changed(user_id: int) -> None:
    await inbox().changed(user_id)
