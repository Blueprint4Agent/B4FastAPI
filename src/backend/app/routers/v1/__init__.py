"""Versioned API routes."""

from . import account_recovery, my_account, oauth, registration, session, sign_in, user_directory

account_routers = (
    registration.router,
    sign_in.router,
    oauth.router,
    session.router,
    my_account.router,
    user_directory.router,
    account_recovery.router,
)
