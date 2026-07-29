"""Unit tests for the formatting layer.

These run fully offline against representative Valet API payloads, so CI needs
no network access. They lock in the markdown/json contract of each tool.
"""

from boc_valet_mcp.formatting import (
    ResponseFormat,
    format_observations,
    format_series_list,
)

SERIES_PAYLOAD = {
    "series": {
        "FXUSDCAD": {
            "label": "US dollar to Canadian dollar daily exchange rate",
            "description": "US dollar to Canadian dollar daily exchange rate",
        },
        "FXEURCAD": {
            "label": "Euro to Canadian dollar daily exchange rate",
            "description": "Euro to Canadian dollar daily exchange rate",
        },
        "CPIXCORE": {
            "label": "CPI-trim, Bank of Canada core inflation",
            "description": "Consumer Price Index core measure",
        },
    }
}

OBS_PAYLOAD = {
    "seriesDetail": {"FXUSDCAD": {"label": "USD/CAD daily exchange rate"}},
    "observations": [
        {"d": "2024-01-02", "FXUSDCAD": {"v": "1.3316"}},
        {"d": "2024-01-03", "FXUSDCAD": {"v": "1.3357"}},
    ],
}


def test_series_list_search_filters_by_label():
    out = format_series_list(
        SERIES_PAYLOAD, search="euro", limit=25, offset=0, fmt=ResponseFormat.MARKDOWN
    )
    assert "FXEURCAD" in out
    assert "FXUSDCAD" not in out


def test_series_list_pagination_reports_more():
    out = format_series_list(
        SERIES_PAYLOAD, search=None, limit=1, offset=0, fmt=ResponseFormat.JSON
    )
    assert '"has_more": true' in out
    assert '"next_offset": 1' in out


def test_series_list_no_match_message():
    out = format_series_list(
        SERIES_PAYLOAD, search="zzzz", limit=25, offset=0, fmt=ResponseFormat.MARKDOWN
    )
    assert "No series matched" in out


def test_observations_markdown_table():
    out = format_observations(OBS_PAYLOAD, ResponseFormat.MARKDOWN)
    assert "| Date | FXUSDCAD |" in out
    assert "1.3316" in out
    assert "2 observation(s)." in out


def test_observations_empty():
    out = format_observations({"observations": []}, ResponseFormat.MARKDOWN)
    assert "No observations" in out


def test_observations_json_passthrough():
    out = format_observations(OBS_PAYLOAD, ResponseFormat.JSON)
    assert '"FXUSDCAD"' in out
    assert '"1.3316"' in out
