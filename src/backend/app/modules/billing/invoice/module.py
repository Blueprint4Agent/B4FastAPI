from dataclasses import asdict

from app.modules.billing.common.access import payment_session
from app.modules.billing.common.domain.entity import PaymentRecord
from app.modules.billing.common.domain.policy import BillingPolicy
from app.modules.billing.common.domain.provider import PaymentProvider
from app.modules.billing.common.exceptions import SessionNotFound
from app.modules.billing.common.repository import CustomerRepository

from .interface import BillingInvoiceModule, InvoiceDetail, InvoiceLine, InvoicePage, InvoiceSummary


class BillingInvoiceModuleImpl(BillingInvoiceModule):
    def __init__(self, customers: CustomerRepository, payments: PaymentProvider):
        self._customers = customers
        self._payments = payments

    async def list_invoices(
        self, user_id: int, limit: int, starting_after: str | None
    ) -> InvoicePage:
        async with payment_session(self._payments) as client:
            owner = await self._customers.get(user_id, self._payments.livemode)
            if not owner or not owner.customer_id:
                return InvoicePage(items=(), has_more=False)
            params = {"customer": owner.customer_id, "limit": limit}
            if starting_after:
                cursor = await client.get_invoice(starting_after)
                BillingPolicy.check_owner(cursor, owner.customer_id, owner.livemode)
                params["starting_after"] = starting_after
            page = await client.list_invoices(params=params)
            for item in page.data:
                BillingPolicy.check_owner(item, owner.customer_id, owner.livemode)
            return InvoicePage(
                items=tuple(self._invoice_summary(item) for item in page.data),
                has_more=page.has_more,
                next_cursor=page.data[-1].id if page.has_more and page.data else None,
            )

    async def invoice_detail(self, user_id: int, invoice_id: str) -> InvoiceDetail:
        async with payment_session(self._payments) as client:
            owner = await self._customers.get(user_id, self._payments.livemode)
            if not owner or not owner.customer_id:
                raise SessionNotFound()
            item = await client.get_invoice(invoice_id)
            BillingPolicy.check_owner(item, owner.customer_id, owner.livemode)
            return InvoiceDetail(
                **asdict(self._invoice_summary(item)),
                subtotal=item.subtotal,
                total=item.total,
                amount_paid=item.amount_paid,
                amount_due=item.amount_due,
                pdf_url=item.invoice_pdf,
                lines=tuple(
                    InvoiceLine(
                        description=line.description or "",
                        amount=line.amount,
                        quantity=line.quantity,
                    )
                    for line in item.lines.data
                ),
                lines_has_more=item.lines.has_more,
            )

    @staticmethod
    def _invoice_summary(item: PaymentRecord) -> InvoiceSummary:
        return InvoiceSummary(
            id=item.id,
            number=item.number,
            created=item.created,
            status=item.status or "draft",
            amount=item.amount_paid if item.status == "paid" else item.amount_due,
            currency=item.currency,
            url=item.hosted_invoice_url,
        )
