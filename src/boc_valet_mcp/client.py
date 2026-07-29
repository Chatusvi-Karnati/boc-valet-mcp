"""Async HTTP client for the Bank of Canada Valet API.

The Valet API is a free, public, key-less REST API published by the Bank of
Canada. Docs: https://www.bankofcanada.ca/valet/docs

This module centralizes the base URL, the shared ``httpx`` client, and error
handling so the tool layer in ``server.py`` stays thin and consistent.
"""

from __future__ import annotations

from typing import Any

import httpx

BASE_URL = "https://www.bankofcanada.ca/valet"
DEFAULT_TIMEOUT = 20.0
USER_AGENT = "boc-valet-mcp/1.0 (+https://github.com/Chatusvi-Karnati/boc-valet-mcp)"


class ValetAPIError(Exception):
    """Raised when the Valet API returns an error or cannot be reached.

    The message is written to be shown directly to an LLM agent, so it should
    explain what went wrong and what to try next.
    """


async def valet_get(path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Perform a GET request against the Valet API and return parsed JSON.

    Args:
        path: Path below ``/valet`` beginning with a slash, e.g.
            ``"/observations/FXUSDCAD/json"``.
        params: Optional query-string parameters.

    Returns:
        The decoded JSON body as a dict.

    Raises:
        ValetAPIError: With an actionable message on any HTTP, network, or
            decode failure.
    """
    url = f"{BASE_URL}{path}"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=headers) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        raise ValetAPIError(_describe_status_error(exc)) from exc
    except httpx.TimeoutException as exc:
        raise ValetAPIError(
            "The Bank of Canada Valet API timed out. It may be briefly "
            "unavailable — please try again in a moment."
        ) from exc
    except httpx.HTTPError as exc:
        raise ValetAPIError(
            f"Could not reach the Bank of Canada Valet API: {exc}. "
            "Check network connectivity and try again."
        ) from exc
    except ValueError as exc:  # JSON decode failure
        raise ValetAPIError(
            "The Valet API returned a response that was not valid JSON. "
            "This usually means the series or group name was malformed."
        ) from exc


def _describe_status_error(exc: httpx.HTTPStatusError) -> str:
    """Turn an HTTP status error into an agent-friendly message."""
    status = exc.response.status_code
    if status == 404:
        return (
            "Not found (404). The series or group name does not exist. "
            "Use 'boc_list_series' or 'boc_list_groups' to discover valid "
            "names — for example 'FXUSDCAD' for the US dollar exchange rate."
        )
    if status == 400:
        return (
            "Bad request (400). One of the parameters was invalid — check the "
            "date format is YYYY-MM-DD and that start_date is before end_date."
        )
    if status == 429:
        return "Rate limited (429). Please wait a few seconds and retry."
    if 500 <= status < 600:
        return f"The Valet API had a server error ({status}). Try again shortly."
    return f"The Valet API request failed with HTTP {status}."
