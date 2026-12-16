from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class InvoiceSummary:
    id: str
    number: str | None
    created: int
    status: str
    amount: int
    currency: str
    url: str | None


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    description: str
    amount: int
    quantity: int | None


@dataclass(frozen=True, slots=True)
class InvoiceDetail(InvoiceSummary):
    subtotal: int
    total: int
    amount_paid: int
    amount_due: int
    pdf_url: str | None
    lines: tuple[InvoiceLine, ...]
    lines_has_more: bool


@dataclass(frozen=True, slots=True)
class InvoicePage:
    items: tuple[InvoiceSummary, ...]
    has_more: bool
    next_cursor: str | None = None


class BillingInvoiceModule(Protocol):
    async def list_invoices(
        self, user_id: int, limit: int, starting_after: str | None
    ) -> InvoicePage: ...
    async def invoice_detail(self, user_id: int, invoice_id: str) -> InvoiceDetail: ...
