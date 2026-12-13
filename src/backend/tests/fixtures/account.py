from app.common.config.runtime import mail_config


def request_delete_code(client, headers, monkeypatch):
    from unittest.mock import AsyncMock

    from app.core.mail.queue import MAIL_QUEUE_SERVICE

    monkeypatch.setattr(mail_config, "EMAIL_ENABLED", True)
    publish = AsyncMock()
    monkeypatch.setattr(MAIL_QUEUE_SERVICE, "enqueue_account_deletion", publish)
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
