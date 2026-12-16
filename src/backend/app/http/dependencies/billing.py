from typing import Annotated

from fastapi import Path, Query, Request

from app.config.runtime import billing_inputs

CheckoutId = Annotated[str, Path(pattern=billing_inputs.checkout, max_length=255)]
InvoiceId = Annotated[str, Path(pattern=billing_inputs.invoice, max_length=255)]
MethodId = Annotated[str, Path(pattern=billing_inputs.method, max_length=255)]
IntentId = Annotated[str, Path(pattern=billing_inputs.intent, max_length=255)]
InvoiceCursor = Annotated[str | None, Query(pattern=billing_inputs.invoice, max_length=255)]
MethodCursor = Annotated[str | None, Query(pattern=billing_inputs.method, max_length=255)]


WEBHOOK_REQUEST = {
    "parameters": [
        {
            "in": "header",
            "name": billing_inputs.signature_header,
            "required": True,
            "schema": {"type": "string"},
        }
    ],
    "requestBody": {
        "required": True,
        "description": f"Original signed JSON event, up to {billing_inputs.webhook_max_bytes} bytes. Preserve the exact bytes for verification.",
        "content": {
            "application/json": {"schema": {"type": "object", "additionalProperties": True}}
        },
    },
}


def webhook_signature(request: Request) -> str:
    return request.headers.get(billing_inputs.signature_header, "")
