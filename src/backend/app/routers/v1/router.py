"""Compose URL groups before mounting the versioned API."""

from fastapi import APIRouter

from app.routers.v1 import api_keys, events, inbox, inquiries
from app.routers.v1.admin import demo, status
from app.routers.v1.auth import admin, login, me, oauth, recovery, session, signup
from app.routers.v1.billing import account, catalog, invoices, portal, subscription, webhook

auth_router = APIRouter(prefix="/auth", tags=["Auth"])
auth_router.include_router(signup.router)
auth_router.include_router(login.router)
auth_router.include_router(oauth.router)
auth_router.include_router(session.router)
auth_router.include_router(me.router)
auth_router.include_router(admin.router)
auth_router.include_router(recovery.router)

admin_router = APIRouter(prefix="/admin", tags=["Admin"])
admin_router.include_router(status.router)
admin_router.include_router(demo.router)

billing_router = APIRouter(prefix="/billing", tags=["Billing"])
billing_router.include_router(webhook.router)
billing_router.include_router(account.router)
billing_router.include_router(subscription.router)
billing_router.include_router(catalog.router)
billing_router.include_router(invoices.router)
billing_router.include_router(portal.router)

router = APIRouter()
router.include_router(inbox.router, prefix="/inbox", tags=["Inbox"])
router.include_router(inquiries.router, prefix="/inquiries", tags=["Inquiries"])
router.include_router(admin_router)
router.include_router(auth_router)
router.include_router(api_keys.router, prefix="/api-keys", tags=["API Keys"])
router.include_router(billing_router)
router.include_router(events.router, prefix="/events", tags=["Events"])
