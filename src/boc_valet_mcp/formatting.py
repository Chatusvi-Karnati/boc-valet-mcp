"""Response formatting for Valet API data.

Two output modes are supported everywhere:

* ``markdown`` — compact, human-readable, good for chat surfaces.
* ``json``     — complete structured data for programmatic use.

Keeping this logic in one place means every tool formats consistently and the
tool functions in ``server.py`` stay short.
"""

from __future__ import annotations

import json
from enum import Enum
from typing import Any


class ResponseFormat(str, Enum):
    """Output format for tool responses."""

    MARKDOWN = "markdown"
    JSON = "json"


def _as_items(container: Any) -> list[tuple[str, dict[str, Any]]]:
    """Normalize a Valet ``series``/``groups`` block into ``(name, detail)`` pairs.

    The Valet API sometimes returns these blocks as an object keyed by name and
    sometimes as a list of single-key objects; handle both defensively.
    """
    items: list[tuple[str, dict[str, Any]]] = []
    if isinstance(container, dict):
        for name, detail in container.items():
            items.append((name, detail if isinstance(detail, dict) else {}))
    elif isinstance(container, list):
        for entry in container:
            if isinstance(entry, dict):
                for name, detail in entry.items():
                    items.append((name, detail if isinstance(detail, dict) else {}))
    return items


def format_series_list(
    payload: dict[str, Any],
    search: str | None,
    limit: int,
    offset: int,
    fmt: ResponseFormat,
) -> str:
    """Format the output of a series/group listing with client-side paging."""
    key = "series" if "series" in payload else "groups"
    items = _as_items(payload.get(key, {}))

    if search:
        needle = search.lower()
        items = [
            (name, detail)
            for name, detail in items
            if needle in name.lower()
            or needle in str(detail.get("label", "")).lower()
            or needle in str(detail.get("description", "")).lower()
        ]

    total = len(items)
    window = items[offset : offset + limit]
    has_more = total > offset + len(window)

    if fmt is ResponseFormat.JSON:
        return json.dumps(
            {
                "total_matches": total,
                "count": len(window),
                "offset": offset,
                "has_more": has_more,
                "next_offset": offset + len(window) if has_more else None,
                key: {name: detail for name, detail in window},
            },
            indent=2,
        )

    if not window:
        return f"No {key} matched your query. Try a broader search term."

    lines = [f"**{total} {key} matched** (showing {offset + 1}-{offset + len(window)}):", ""]
    for name, detail in window:
        label = detail.get("label", "")
        desc = detail.get("description", "")
        lines.append(f"- `{name}` — {label}" + (f": {desc}" if desc else ""))
    if has_more:
        lines.append("")
        lines.append(f"_More available — call again with offset={offset + len(window)}._")
    return "\n".join(lines)


def format_observations(payload: dict[str, Any], fmt: ResponseFormat) -> str:
    """Format a time-series observations payload."""
    if fmt is ResponseFormat.JSON:
        return json.dumps(payload, indent=2)

    detail = payload.get("seriesDetail", {}) or {}
    observations = payload.get("observations", []) or []

    if not observations:
        return "No observations were returned for that request."

    series_names = [k for k in observations[0] if k != "d"]

    lines: list[str] = ["**Series:**"]
    for name in series_names:
        label = (detail.get(name, {}) or {}).get("label", name)
        lines.append(f"- `{name}` — {label}")
    lines.append("")

    header = "| Date | " + " | ".join(series_names) + " |"
    divider = "|" + "---|" * (len(series_names) + 1)
    lines.append(header)
    lines.append(divider)

    for obs in observations:
        row = [obs.get("d", "")]
        for name in series_names:
            cell = obs.get(name, {})
            row.append(str(cell.get("v", "")) if isinstance(cell, dict) else str(cell))
        lines.append("| " + " | ".join(row) + " |")

    lines.append("")
    lines.append(f"_{len(observations)} observation(s)._")
    return "\n".join(lines)


def format_series_info(payload: dict[str, Any], fmt: ResponseFormat) -> str:
    """Format single-series or single-group metadata."""
    if fmt is ResponseFormat.JSON:
        return json.dumps(payload, indent=2)

    block = payload.get("seriesDetail") or payload.get("groupDetails") or {}
    if not block:
        return "No metadata was returned for that name."

    lines: list[str] = []
    if isinstance(block, dict) and "label" in block:  # group detail shape
        block = {"_": block}
    for name, detail in (block or {}).items():
        title = name if name != "_" else detail.get("name", "")
        lines.append(f"### {title}")
        for field in ("label", "description"):
            if detail.get(field):
                lines.append(f"- **{field.title()}:** {detail[field]}")
        lines.append("")
    return "\n".join(lines).strip()
