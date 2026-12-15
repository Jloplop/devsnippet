"""Structured logging configuration with structlog."""

import logging
import sys
from typing import Any

import structlog
from structlog.types import EventDict, Processor

from app.core.config import get_settings


def add_log_level(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add log level to event dict."""
    event_dict["level"] = method_name.upper()
    return event_dict


def add_timestamp(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add ISO timestamp to event dict."""
    from datetime import UTC, datetime
    event_dict["timestamp"] = datetime.now(UTC).isoformat()
    return event_dict


def drop_color_message_key(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Drop color_message key if present."""
    event_dict.pop("color_message", None)
    return event_dict


def sanitize_secrets(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Remove sensitive data from logs."""
    sensitive_keys = {
        "password", "secret", "token", "api_key", "apikey",
        "authorization", "cookie", "session", "jwt", "refresh",
        "access_token", "refresh_token", "dsn", "connection_string",
    }

    def _sanitize(obj: Any, path: str = "") -> Any:
        if isinstance(obj, dict):
            return {
                k: _sanitize(v, f"{path}.{k}" if path else k)
                for k, v in obj.items()
                if not any(s in k.lower() for s in sensitive_keys)
            }
        elif isinstance(obj, list):
            return [_sanitize(item, f"{path}[{i}]") for i, item in enumerate(obj)]
        else:
            # Mask long strings that might be tokens
            if isinstance(obj, str) and len(obj) > 20 and "." in obj and " " not in obj:
                return f"{obj[:8]}...{obj[-4:]}"
            return obj

    return _sanitize(event_dict)


def setup_logging() -> None:
    """Configure structlog for the application."""
    settings = get_settings()

    # Standard library logging config
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    )

    # Processors pipeline
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        add_timestamp,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        drop_color_message_key,
        sanitize_secrets,
    ]

    if settings.ENVIRONMENT == "development":
        # Pretty console output for development
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]
    else:
        # JSON output for production
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Silence noisy loggers in production
    if settings.ENVIRONMENT != "development":
        for logger_name in [
            "uvicorn.access",
            "sqlalchemy.engine",
            "httpx",
            "httpcore",
            "redis",
            "arq",
        ]:
            logging.getLogger(logger_name).setLevel(logging.WARNING)


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


# ──────────────────────────────────────────────
# Context Helpers
# ──────────────────────────────────────────────
def bind_request_context(
    request_id: str,
    method: str,
    path: str,
    user_id: str | None = None,
    ip: str | None = None,
) -> None:
    """Bind request context to current logger."""
    structlog.contextvars.bind_contextvars(
        request_id=request_id,
        http_method=method,
        http_path=path,
        user_id=user_id,
        client_ip=ip,
    )


def clear_request_context() -> None:
    """Clear request context."""
    structlog.contextvars.clear_contextvars()


# ──────────────────────────────────────────────
# Audit Logging
# ──────────────────────────────────────────────
def log_audit(
    action: str,
    resource_type: str,
    resource_id: str,
    user_id: str,
    success: bool = True,
    details: dict | None = None,
    ip: str | None = None,
) -> None:
    """Log an audit event."""
    logger = get_logger("audit")
    logger.info(
        "audit_event",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        success=success,
        details=details or {},
        client_ip=ip,
    )