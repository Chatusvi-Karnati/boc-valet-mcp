"""Bank of Canada Valet API MCP server.

Exposes the Bank of Canada's public economic and financial data (exchange
rates, interest rates, inflation and more) to LLM agents through the Model
Context Protocol.

Run locally over stdio:

    boc-valet-mcp

The Valet API requires no API key.
"""

from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .client import ValetAPIError, valet_get
from .formatting import (
    ResponseFormat,
    format_observations,
    format_series_info,
    format_series_list,
)

mcp = FastMCP("boc_valet_mcp")

_DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"

# Reusable annotated parameter types keep the tool signatures readable while
# still carrying full validation + descriptions into the generated schema.
SearchParam = Annotated[
    str | None,
    Field(
        default=None,
        description="Case-insensitive substring to filter by name, label, or "
        "description (e.g. 'exchange rate', 'CORRA', 'inflation').",
        max_length=100,
    ),
]
LimitParam = Annotated[int, Field(default=25, ge=1, le=100, description="Max results to return.")]
OffsetParam = Annotated[int, Field(default=0, ge=0, description="Results to skip (pagination).")]
FormatParam = Annotated[
    ResponseFormat,
    Field(
        default=ResponseFormat.MARKDOWN,
        description="'markdown' for readable output or 'json' for structured data.",
    ),
]


@mcp.tool(
    name="boc_list_series",
    annotations={
        "title": "List / search Bank of Canada data series",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def boc_list_series(
    search: SearchParam = None,
    limit: LimitParam = 25,
    offset: OffsetParam = 0,
    response_format: FormatParam = ResponseFormat.MARKDOWN,
) -> str:
    """Discover available data series in the Bank of Canada Valet API.

    Use this first when you do not already know a series name. Filter with
    'search' to narrow the (large) catalogue, then feed a returned name into
    'boc_get_observations'. Returns a paginated list of series with their
    name, label, and description.
    """
    try:
        payload = await valet_get("/lists/series/json")
    except ValetAPIError as exc:
        return f"Error: {exc}"
    return format_series_list(payload, search, limit, offset, response_format)


@mcp.tool(
    name="boc_list_groups",
    annotations={
        "title": "List / search Bank of Canada data groups",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def boc_list_groups(
    search: SearchParam = None,
    limit: LimitParam = 25,
    offset: OffsetParam = 0,
    response_format: FormatParam = ResponseFormat.MARKDOWN,
) -> str:
    """Discover available data groups (curated bundles of related series).

    Groups collect related series — for example 'FX_RATES_DAILY' bundles the
    daily exchange rates for many currencies. Feed a returned group name into
    'boc_get_group_observations'.
    """
    try:
        payload = await valet_get("/lists/groups/json")
    except ValetAPIError as exc:
        return f"Error: {exc}"
    return format_series_list(payload, search, limit, offset, response_format)


@mcp.tool(
    name="boc_get_series_info",
    annotations={
        "title": "Get metadata for a Bank of Canada series",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def boc_get_series_info(
    name: Annotated[
        str,
        Field(
            description="Exact series name, e.g. 'FXUSDCAD'.",
            min_length=1,
            max_length=100,
        ),
    ],
    response_format: FormatParam = ResponseFormat.MARKDOWN,
) -> str:
    """Get the label and description metadata for a single series.

    Useful for confirming a series is what you expect before pulling its
    observations.
    """
    try:
        payload = await valet_get(f"/series/{name.strip()}/json")
    except ValetAPIError as exc:
        return f"Error: {exc}"
    return format_series_info(payload, response_format)


@mcp.tool(
    name="boc_get_observations",
    annotations={
        "title": "Get Bank of Canada time-series observations",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def boc_get_observations(
    series_names: Annotated[
        str,
        Field(
            description="One series name, or several comma-separated "
            "(e.g. 'FXUSDCAD' or 'FXUSDCAD,FXEURCAD').",
            min_length=1,
            max_length=300,
        ),
    ],
    start_date: Annotated[
        str | None,
        Field(default=None, description="Start date, YYYY-MM-DD.", pattern=_DATE_PATTERN),
    ] = None,
    end_date: Annotated[
        str | None,
        Field(default=None, description="End date, YYYY-MM-DD.", pattern=_DATE_PATTERN),
    ] = None,
    recent: Annotated[
        int | None,
        Field(
            default=None,
            description="Return only the N most recent observations. Handy when "
            "you just want the latest value(s) and no date range.",
            ge=1,
            le=1000,
        ),
    ] = None,
    response_format: FormatParam = ResponseFormat.MARKDOWN,
) -> str:
    """Retrieve observations (the actual data points) for one or more series.

    This is the core tool. Supply a date range with 'start_date'/'end_date',
    or ask for the latest values with 'recent'. Multiple comma-separated series
    are returned side by side for easy comparison.

    Example: series_names='FXUSDCAD', recent=1 returns the latest USD/CAD rate.
    """
    cleaned = ",".join(p.strip() for p in series_names.split(",") if p.strip())
    if not cleaned:
        return "Error: provide at least one series name."

    query: dict[str, object] = {}
    if recent is not None:
        query["recent"] = recent
    if start_date:
        query["start_date"] = start_date
    if end_date:
        query["end_date"] = end_date
    try:
        payload = await valet_get(f"/observations/{cleaned}/json", params=query or None)
    except ValetAPIError as exc:
        return f"Error: {exc}"
    return format_observations(payload, response_format)


@mcp.tool(
    name="boc_get_group_observations",
    annotations={
        "title": "Get observations for a Bank of Canada group",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
)
async def boc_get_group_observations(
    group_name: Annotated[
        str,
        Field(
            description="Group name, e.g. 'FX_RATES_DAILY' for daily exchange rates.",
            min_length=1,
            max_length=100,
        ),
    ],
    recent: Annotated[int | None, Field(default=None, ge=1, le=1000)] = None,
    response_format: FormatParam = ResponseFormat.MARKDOWN,
) -> str:
    """Retrieve observations for every series in a group in one call.

    For example group_name='FX_RATES_DAILY', recent=1 returns the latest daily
    exchange rate for all published currencies at once.
    """
    query: dict[str, object] = {}
    if recent is not None:
        query["recent"] = recent
    try:
        payload = await valet_get(
            f"/observations/group/{group_name.strip()}/json", params=query or None
        )
    except ValetAPIError as exc:
        return f"Error: {exc}"
    return format_observations(payload, response_format)


def main() -> None:
    """Console-script entry point: run the server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
