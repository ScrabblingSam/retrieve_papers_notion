"""General utility helpers."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from .errors import ValidationError


TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def parse_iso_date(value: str | None, field_name: str) -> date | None:
    """Parse a YYYY-MM-DD value or return None."""

    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(
            f"{field_name} must be an ISO date in YYYY-MM-DD format.",
            details={"field": field_name, "value": value},
        ) from exc


def strip_markup(text: str | None) -> str | None:
    """Remove simple markup tags and collapse whitespace."""

    if not text:
        return None
    stripped = TAG_RE.sub(" ", text)
    stripped = WHITESPACE_RE.sub(" ", stripped).strip()
    return stripped or None


def normalize_whitespace(text: str | None) -> str | None:
    """Collapse whitespace in plain text."""

    if text is None:
        return None
    normalized = WHITESPACE_RE.sub(" ", text).strip()
    return normalized or None


def ensure_string(value: Any, field_name: str) -> str:
    """Validate that a value is a non-empty string."""

    if not isinstance(value, str):
        raise ValidationError(
            f"{field_name} must be a string.",
            details={"field": field_name, "value": value},
        )
    normalized = value.strip()
    if not normalized:
        raise ValidationError(
            f"{field_name} must not be empty.",
            details={"field": field_name, "value": value},
        )
    return normalized


def ensure_int(
    value: Any,
    field_name: str,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    """Validate integer inputs with defaults and bounds."""

    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(
            f"{field_name} must be an integer.",
            details={"field": field_name, "value": value},
        )
    if value < minimum or value > maximum:
        raise ValidationError(
            f"{field_name} must be between {minimum} and {maximum}.",
            details={"field": field_name, "value": value},
        )
    return value


def ensure_object(value: Any, field_name: str) -> dict[str, Any]:
    """Validate JSON-object-like tool input."""

    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValidationError(
            f"{field_name} must be a JSON object.",
            details={"field": field_name, "value": value},
        )
    return value


def ensure_string_list(
    value: Any,
    field_name: str,
    allowed: set[str],
) -> list[str]:
    """Validate a list of allowed strings."""

    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValidationError(
            f"{field_name} must be a list of strings.",
            details={"field": field_name, "value": value},
        )
    normalized = []
    for item in value:
        lowered = item.strip().lower()
        if lowered not in allowed:
            raise ValidationError(
                f"{field_name} contains an unsupported source.",
                details={"field": field_name, "value": item, "allowed": sorted(allowed)},
            )
        normalized.append(lowered)
    return normalized


def text_from_itertext(element: Any) -> str | None:
    """Extract normalized text from an XML element."""

    if element is None:
        return None
    return normalize_whitespace("".join(element.itertext()))


def sanitize_filename(value: str) -> str:
    """Convert a paper identifier into a safe filename."""

    cleaned = FILENAME_RE.sub("_", value.strip())
    cleaned = cleaned.strip("._")
    return cleaned or "paper"


def json_dumps(data: Any) -> str:
    """Serialize deterministic JSON for MCP text content."""

    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)


def read_dotenv(path: Path) -> dict[str, str]:
    """Read a simple KEY=VALUE .env file."""

    env: dict[str, str] = {}
    if not path.exists():
        return env
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            env[key] = value
    return env
