import logging
from contextlib import closing

from fastapi.testclient import TestClient

from app.common.logging import get_logger
from app.infrastructure.observability.logging import configure_request_context_logging
from app.infrastructure.observability.request_context import (
    REQUEST_ID_HEADER,
    TRACE_ID_HEADER,
    reset_request_context,
    set_request_context,
)
from app.main import app


def test_request_context_headers_are_generated() -> None:
    with TestClient(app) as client:
        response = client.get("/ping")

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER]
    assert response.headers[TRACE_ID_HEADER]
    assert len(response.headers[TRACE_ID_HEADER]) == 32


def test_request_context_preserves_inbound_request_id() -> None:
    request_id = "client-request-123"

    with TestClient(app) as client:
        response = client.get("/ping", headers={REQUEST_ID_HEADER: request_id})

    assert response.status_code == 200
    assert response.headers[REQUEST_ID_HEADER] == request_id


def test_request_context_uses_traceparent_trace_id() -> None:
    trace_id = "0af7651916cd43dd8448eb211c80319c"
    traceparent = f"00-{trace_id}-b7ad6b7169203331-01"

    with TestClient(app) as client:
        response = client.get("/ping", headers={"traceparent": traceparent})

    assert response.status_code == 200
    assert response.headers[TRACE_ID_HEADER] == trace_id


def test_log_record_includes_request_context(caplog) -> None:
    request_id = "test-request-id"
    trace_id = "0af7651916cd43dd8448eb211c80319c"
    logger = get_logger("test.request_context")
    configure_request_context_logging()
    tokens = set_request_context(request_id=request_id, trace_id=trace_id)

    try:
        with caplog.at_level(logging.INFO, logger=logger.name):
            logger.info("Test log event (sample=%s).", "value")
    finally:
        reset_request_context(tokens)

    matching_records = [
        record for record in caplog.records if record.name == logger.name and record.message
    ]
    assert matching_records
    assert matching_records[-1].request_id == request_id
    assert matching_records[-1].trace_id == trace_id


def test_one_safe_route_log_per_request(caplog):
    """Responses and exceptions share a single sanitized record, even under a prefix."""
    from fastapi import FastAPI

    from app.http.exception_handlers import register_exception_handlers
    from app.http.middleware import PrefixPathMiddleware, RequestLoggingMiddleware
    from app.modules.auth.credential.exceptions import InvalidCredentials

    application = FastAPI(root_path="/demo")
    register_exception_handlers(application)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(PrefixPathMiddleware, base_path="/demo")

    @application.post("/items/{key}")
    async def item(key: str):
        if key == "private-domain":
            raise InvalidCredentials()
        if key == "private-failure":
            raise RuntimeError("private-detail")
        return {"value": key}

    client = TestClient(application, raise_server_exceptions=False)
    for key, expected, level, error in (
        ("private-ok", 200, logging.INFO, ""),
        ("private-domain", 401, logging.WARNING, "INVALID_CREDENTIALS"),
        ("private-failure", 500, logging.ERROR, "INTERNAL_ERROR"),
    ):
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="uvicorn.access"):
            response = client.post(
                f"/items/{key}?code=private-query",
                headers={
                    "Authorization": "Bearer private-auth",
                    "Cookie": "session=private-cookie",
                },
                json={"password": "private-body"},
            )
        assert response.status_code == expected
        (record,) = [r for r in caplog.records if r.name == "uvicorn.access"]
        assert record.http_route == "/items/{key}" and record.endpoint == "item"
        assert record.http_status == expected and record.levelno == level
        assert record.error_code == error and record.duration_ms >= 0
        assert "private" not in repr(record.__dict__)


def test_error_location_is_only_exposed_in_debug(caplog):
    """Use a real domain failure to check the origin rather than the logging call site."""
    from linecache import getline
    from pathlib import Path
    from unittest.mock import AsyncMock

    from fastapi import FastAPI

    from app.http.exception_handlers import register_exception_handlers
    from app.http.middleware import RequestLoggingMiddleware
    from app.modules.auth.credential.module import CredentialModuleImpl

    application = FastAPI()
    register_exception_handlers(application)
    application.add_middleware(RequestLoggingMiddleware)
    repository = AsyncMock()
    repository.find.return_value = None
    credentials = CredentialModuleImpl(repository, AsyncMock())

    @application.get("/owner")
    async def owner():
        return await credentials.password_owner(1)

    client = TestClient(application)
    for level in (logging.INFO, logging.DEBUG):
        caplog.clear()
        with caplog.at_level(level, logger="uvicorn.access"):
            response = client.get("/owner")
        assert response.status_code == 401
        (record,) = [r for r in caplog.records if r.name == "uvicorn.access"]
        assert "INVALID_CREDENTIALS" in record.getMessage()
        assert "module.py" not in response.text
        if level == logging.INFO:
            assert not record.error_location and "module.py" not in record.getMessage()
        else:
            location, function = record.error_location.split()
            file, line = location.split(":")
            assert file == "app/modules/auth/credential/module.py"
            assert function == "_current"
            assert "raise InvalidCredentials" in getline(
                str(Path(__file__).parents[1] / file), int(line)
            )
            assert record.error_location in record.getMessage()


def test_uvicorn_exception_detail_is_debug_only(monkeypatch):
    from app.infrastructure.observability import logging as log_config

    for debug in (False, True):
        monkeypatch.setattr(log_config, "_REQUEST_CONTEXT_LOG_ENABLED", debug)
        error = RuntimeError("private-detail")
        record = logging.LogRecord(
            "uvicorn.error",
            logging.ERROR,
            "",
            0,
            "Exception in ASGI application\n",
            (),
            (RuntimeError, error, None),
        )
        assert log_config.RequestContextFilter().filter(record)
        assert bool(record.exc_info) == debug


def test_request_logging_is_correlated_and_does_not_log_unknown_paths(caplog):
    with caplog.at_level(logging.INFO, logger="uvicorn.access"):
        client = TestClient(app)
        response = client.get("/ping", headers={REQUEST_ID_HEADER: "correlated"})
        client.get("/api/v1/hidden-value?token=secret")
    ping, unknown = [r for r in caplog.records if r.name == "uvicorn.access"]
    assert ping.request_id == "correlated"
    assert ping.trace_id == response.headers[TRACE_ID_HEADER]
    assert ping.http_route == "/ping"
    assert "hidden-value" not in unknown.getMessage() and "secret" not in unknown.getMessage()


def test_access_console_and_export_receive_only_route_summaries(monkeypatch, tmp_path):
    """Drop raw Uvicorn access duplicates, but keep diagnostics and file preflights."""
    import io

    from app.infrastructure.observability.logging import RouterAccessFilter

    output = io.StringIO()
    console = logging.StreamHandler(output)
    path = tmp_path / "access.log"
    access = logging.getLogger("uvicorn.access")
    with closing(logging.FileHandler(path)) as file_handler:
        monkeypatch.setattr(access, "handlers", [console, file_handler])
        monkeypatch.setattr(access, "level", logging.INFO)
        configure_request_context_logging()
        configure_request_context_logging()
        assert sum(isinstance(f, RouterAccessFilter) for f in access.filters) == 1
        access.info('%s - "%s %s HTTP/%s" %d', "127.0.0.1", "GET", "/ping?token=secret", "1.1", 200)
        client = TestClient(app)
        client.get("/ping?token=secret")
        access.info(
            "preflight",
            extra={
                "http_route": "<unmatched>",
                "http_method": "OPTIONS",
                "http_status": 204,
                "duration_ms": 0.1,
                "error_code": "",
            },
        )
        access.warning("diagnostic")
    rendered = output.getvalue()
    assert "200 OK" in rendered and "ms" in rendered
    assert "preflight" not in rendered and "OPTIONS" not in rendered
    assert "preflight" in path.read_text()
    for text in (rendered, path.read_text()):
        assert text.count("/ping") == 1 and "secret" not in text
        assert "diagnostic" in text


def test_stream_logs_headers_before_reading_body_and_skips_metrics(caplog):
    import asyncio

    from fastapi import FastAPI
    from fastapi.responses import StreamingResponse

    from app.http.middleware import RequestLoggingMiddleware

    application = FastAPI()
    application.add_middleware(RequestLoggingMiddleware)

    @application.get("/metrics", include_in_schema=False)
    async def metrics():
        return {}

    @application.get("/stream")
    async def stream():
        async def frames():
            assert any(getattr(r, "http_route", "") == "/stream" for r in caplog.records)
            await asyncio.sleep(0)
            yield "data: private-event\n\n"

        return StreamingResponse(frames(), media_type="text/event-stream")

    with caplog.at_level(logging.INFO, logger="uvicorn.access"):
        client = TestClient(application)
        client.get("/metrics")
        assert "private-event" in client.get("/stream").text
    (record,) = [r for r in caplog.records if r.name == "uvicorn.access"]
    assert record.http_route == "/stream" and "private-event" not in record.getMessage()


def test_compact_levels_keep_error_context_traceback_and_file_formatter(monkeypatch, tmp_path):
    """Scenario: all console levels are aligned without losing error IDs, traceback or file formatting."""
    import io
    import re

    import app.infrastructure.observability.logging as app_logging

    # Given: a console and a caller-configured file handler, with normal INFO context policy.
    output = io.StringIO()
    console_handler = logging.StreamHandler(output)
    file_path = tmp_path / "app.log"
    file_handler = logging.FileHandler(file_path)
    original_formatter = logging.Formatter("%(name)s | %(levelname)s | %(message)s")
    file_handler.setFormatter(original_formatter)
    target = logging.getLogger("uvicorn")
    monkeypatch.setattr(target, "handlers", [console_handler, file_handler])
    monkeypatch.setattr(target, "level", logging.DEBUG)
    monkeypatch.setattr(app_logging, "_REQUEST_CONTEXT_LOG_ENABLED", False)
    configure_request_context_logging()
    logger = get_logger("services.example")
    tokens = set_request_context(request_id="request-test", trace_id="trace-test")
    # When: an application emits each standard level and an exception.
    try:
        logger.info("Information")
        logger.warning("Retry scheduled")
        logger.debug("Debug details")
        try:
            raise ValueError("Example failure")
        except ValueError:
            logger.exception("Request failed")
        logger.critical("Critical failure")
        file_handler.flush()
        # Then: aligned readable headers coexist with the original diagnostic evidence.
        rendered = output.getvalue()
        for level in ("INFO", "WARNING", "DEBUG", "ERROR", "CRITICAL"):
            assert re.search(rf"\d{{2}}:\d{{2}}:\d{{2}}  {level}\s+", rendered)
        assert "[services.example] Debug details" in rendered
        assert (
            "[services.example] Request failed request_id=request-test trace_id=trace-test"
            in rendered
        )
        assert "Traceback (most recent call last)" in rendered
        assert "ValueError: Example failure" in rendered
        assert "\x1b" not in rendered
        assert file_handler.formatter is original_formatter
        assert "uvicorn.app.services.example | WARNING | Retry scheduled" in file_path.read_text()
    finally:
        reset_request_context(tokens)
        file_handler.close()


def test_debug_mode_keeps_source_and_request_ids(monkeypatch):
    """Scenario: DEBUG mode retains source and correlation IDs even for INFO messages."""
    import app.infrastructure.observability.logging as app_logging

    # Given: verbose diagnostic context with the compact visual format.
    monkeypatch.setattr(app_logging, "_REQUEST_CONTEXT_LOG_ENABLED", True)
    tokens = set_request_context(request_id="debug-request", trace_id="debug-trace")
    formatter = app_logging.CompactLogFormatter(
        fmt=app_logging.LOG_FORMAT_CONSOLE, datefmt=app_logging.LOG_DATE_FORMAT, use_colors=False
    )
    # When: an INFO message is formatted in DEBUG mode.
    try:
        record = get_logger("services.example").makeRecord(
            "uvicorn.app.services.example", logging.INFO, "", 0, "Checked", (), None
        )
        rendered = formatter.format(record)
    finally:
        reset_request_context(tokens)
    # Then: compact formatting preserves the configured diagnostic context.
    assert "[services.example] Checked" in rendered
    assert "request_id=debug-request trace_id=debug-trace" in rendered
    assert record.msg == "Checked"


def test_request_field_colors_preserve_visible_alignment_and_original_records():
    """Scenario: HTTP verbs, time and API path use distinct colors without shifting columns."""
    from rich.text import Text

    from app.infrastructure.observability.logging import CompactAccessFormatter

    # Given: explicitly enabled terminal colors and a plain formatter for comparison.
    format_string = "%(asctime)s  %(method)s %(path)s %(status_code)s"
    colored = CompactAccessFormatter(fmt=format_string, datefmt="%H:%M:%S", use_colors=True)
    plain = CompactAccessFormatter(fmt=format_string, datefmt="%H:%M:%S", use_colors=False)
    methods = {
        "GET": 32,
        "POST": 36,
        "PUT": 33,
        "PATCH": 35,
        "DELETE": 31,
        "HEAD": 34,
        "OPTIONS": 90,
    }
    status_columns = set()
    # When: each HTTP verb is rendered using identical request fields.
    for method, ansi_color in methods.items():
        args = ("127.0.0.1:12345", method, "/api/v1/example?q=test", "1.1", 200)
        record = logging.LogRecord(
            "uvicorn.access", logging.INFO, "", 0, "%s %s %s %s %s", args, None
        )
        record.http_method = method
        record.http_route = "/api/v1/example"
        record.http_status = 200
        record.duration_ms = 1
        record.error_code = ""
        rendered = colored.format(record)
        visible = Text.from_ansi(rendered).plain
        # Then: the requested palette is distinct while visible text and original args stay intact.
        assert f"\x1b[{ansi_color}m{method}" in rendered
        assert "\x1b[38;5;75m/api/v1/example" in rendered
        assert rendered.startswith("\x1b[38;5;245m")
        assert visible == plain.format(record)
        assert record.args == args
        status_columns.add(visible.index("200 OK"))
    assert len(status_columns) == 1


def test_console_color_detection_respects_no_color_and_redirected_streams(monkeypatch):
    """Scenario: NO_COLOR and nonterminal output never acquire ANSI escape sequences."""
    import io

    from app.infrastructure.observability.logging import _console_uses_colors

    # Given: redirected output and an emulated color-capable terminal.
    class Terminal(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.delenv("FORCE_COLOR", raising=False)
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("TERM", "xterm-256color")
    # When/Then: only a terminal without NO_COLOR supports colored fields.
    assert not _console_uses_colors(logging.StreamHandler(io.StringIO()))
    assert _console_uses_colors(logging.StreamHandler(Terminal()))
    monkeypatch.setenv("NO_COLOR", "1")
    assert not _console_uses_colors(logging.StreamHandler(Terminal()))


def test_internal_failure_reports_keep_correlation_and_redact_details(caplog):
    import asyncio
    from unittest.mock import AsyncMock

    from app.common.logging import report_error
    from app.infrastructure.observability.task_context import task_log_context
    from app.modules.auth.verification.module import VerificationModuleImpl

    repository = AsyncMock()
    repository.clear.side_effect = RuntimeError("sensitive@example.com")
    tokens = set_request_context(request_id="request-test", trace_id="trace-test")
    try:
        for level in (logging.INFO, logging.DEBUG):
            caplog.clear()
            with caplog.at_level(level, logger="uvicorn.app.recovery"):
                asyncio.run(VerificationModuleImpl(repository).cleanup_deleted(42))
                with task_log_context(task_id="task-test", trace_id="worker-trace"):
                    report_error(code="PHOTO_STORAGE_MISMATCH")
                    report_error(code="sensitive@example.com")
            failure, task, unknown = [r for r in caplog.records if r.name == "uvicorn.app.recovery"]
            assert failure.request_id == "request-test" and failure.trace_id == "trace-test"
            assert failure.error_code == "VERIFICATION_CLEANUP_FAILED"
            assert failure.levelno == logging.ERROR and failure.exc_info is None
            assert task.task_id == "task-test" and task.trace_id == "worker-trace"
            assert task.request_id == "" and task.levelno == logging.WARNING
            assert unknown.error_code == "INTERNAL_ERROR"
            assert "sensitive@example.com" not in repr(
                [r.__dict__ for r in (failure, task, unknown)]
            )
            if level == logging.DEBUG:
                assert "app/modules/auth/verification/module.py:" in failure.error_location
                assert "RuntimeError" in failure.getMessage()
            else:
                assert failure.getMessage() == "VERIFICATION_CLEANUP_FAILED"
                assert not failure.error_location
    finally:
        reset_request_context(tokens)


def test_provider_redirect_logs_one_safe_error(caplog):
    response = TestClient(app).get(
        "/api/v1/auth/oauth/google/callback?error=private-provider-message", follow_redirects=False
    )
    assert response.status_code == 307
    (record,) = [r for r in caplog.records if r.name == "uvicorn.access"]
    assert record.error_code == "OAUTH_PROVIDER_ERROR" and record.levelno == logging.WARNING
    assert "private-provider-message" not in record.getMessage()
