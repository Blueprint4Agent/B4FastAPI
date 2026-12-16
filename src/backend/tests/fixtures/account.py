from app.config.runtime import mail_config
from app.injection import container
from app.modules.notification.outbox.domain.mail import MailQueue


def request_delete_code(client, headers, monkeypatch):
    from unittest.mock import AsyncMock

    mail_queue = container().resolve(MailQueue)

    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    publish = AsyncMock()
    monkeypatch.setattr(mail_queue, "enqueue_account_deletion", publish)
    response = client.post("/api/v1/auth/me/deletion-code", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"expires_in": 600, "retry_after": 30}
    assert client.post("/api/v1/auth/me/deletion-code", headers=headers).status_code == 429
    code = publish.call_args.kwargs["code"]
    assert (
        client.post(
            "/api/v1/auth/me/deletion-code/verify", headers=headers, json={"code": code}
        ).status_code
        == 200
    )
    return code
