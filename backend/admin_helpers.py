"""Pure transformations used to build the admin dashboard."""

from __future__ import annotations

import json
from typing import Any


def parse_stored_analysis_json(raw_value: Any) -> dict[str, Any]:
    if isinstance(raw_value, dict):
        return raw_value
    if not raw_value:
        return {}
    try:
        parsed = json.loads(str(raw_value))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def clamp_admin_score(value: Any) -> float:
    try:
        return round(max(0.0, min(100.0, float(value or 0))), 2)
    except (TypeError, ValueError):
        return 0.0


def isoformat_datetime(value: Any) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else None
