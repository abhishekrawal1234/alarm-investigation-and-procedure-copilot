import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import Field


# Load the .env file from the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

ALARM_API_BASE_URL = os.getenv(
    "ALARM_API_BASE_URL",
    "http://127.0.0.1:8000",
)

ALARM_API_TOKEN = os.getenv("ALARM_API_TOKEN")

mcp = FastMCP("Alarm Management MCP Server")


async def api_request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    Call the Alarm API simulator and return its JSON response.
    """

    if not ALARM_API_TOKEN:
        raise ValueError("ALARM_API_TOKEN is not configured.")

    headers = {
        "Authorization": f"Bearer {ALARM_API_TOKEN}",
    }

    if trace_id:
        headers["trace_id"] = trace_id

    try:
        async with httpx.AsyncClient(
            base_url=ALARM_API_BASE_URL,
            timeout=10.0,
        ) as client:
            response = await client.request(
                method,
                path,
                params=params,
                json=json_body,
                headers=headers,
            )

        response.raise_for_status()

        return response.json()

    except httpx.TimeoutException as exc:
        raise RuntimeError(
            "The Alarm API did not respond within 10 seconds."
        ) from exc

    except httpx.ConnectError as exc:
        raise RuntimeError(
            "Could not connect to the Alarm API. Check that it is running."
        ) from exc

    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code

        if status == 401:
            raise RuntimeError(
                "Alarm API authentication failed. Check ALARM_API_TOKEN."
            ) from exc

        if status == 404:
            raise RuntimeError(
                "The requested asset or alarm was not found."
            ) from exc

        raise RuntimeError(
            f"Alarm API returned HTTP {status}."
        ) from exc


@mcp.tool()
async def search_assets(
    query: str = Field(min_length=1),
    limit: int = Field(default=10, ge=1, le=100),
    unit: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Search for assets by name and optionally filter by unit."""

    params = {
        "query": query,
        "limit": limit,
    }

    if unit is not None:
        params["unit"] = unit

    return await api_request(
        "GET",
        "/assets/search",
        params=params,
        trace_id=trace_id,
    )


@mcp.tool()
async def get_asset_metadata(
    asset_id: str = Field(min_length=1),
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Get metadata and related asset IDs for an asset."""

    return await api_request(
        "GET",
        f"/assets/{asset_id}/metadata",
        trace_id=trace_id,
    )


@mcp.tool()
async def get_alarms(
    asset_id: str = Field(min_length=1),
    status: str | None = None,
    page: int = Field(default=1, ge=1),
    page_size: int = Field(default=50, ge=1, le=200),
    start_time: str | None = None,
    end_time: str | None = None,
    min_severity: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    Retrieve a page of alarms for an asset.

    min_severity returns alarms at or above the requested level:
    low, medium, high, or critical.
    """

    params = {
        "asset_id": asset_id,
        "page": page,
        "page_size": page_size,
    }

    if status is not None:
        params["status"] = status

    if start_time is not None:
        params["start_time"] = start_time

    if end_time is not None:
        params["end_time"] = end_time

    if min_severity is not None:
        params["min_severity"] = min_severity

    return await api_request(
        "GET",
        "/alarms",
        params=params,
        trace_id=trace_id,
    )

@mcp.tool()
async def get_operator_recommendations(
    alarm_id: str = Field(min_length=1),
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Get the simulator's suggested actions and context for an alarm."""

    return await api_request(
        "POST",
        "/recommendations/operator-actions",
        json_body={
            "alarm_id": alarm_id,
            "include_related": True,
            "include_asset_context": True,
            "include_historical_pattern": True,
        },
        trace_id=trace_id,
    )

@mcp.tool()
async def get_alarm_summary(
    asset_id: str = Field(min_length=1),
    start_time: str = Field(min_length=1),
    end_time: str = Field(min_length=1),
    min_severity: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    Summarize alarms for an asset over a time range.

    min_severity includes the selected severity and higher levels.
    If omitted, this demo keeps the previous high/critical default.
    """

    severity_levels = ["low", "medium", "high", "critical"]

    if min_severity is None:
        severities = ["high", "critical"]
    else:
        min_severity = min_severity.strip().lower()

        if min_severity not in severity_levels:
            raise ValueError(
                "min_severity must be low, medium, high, or critical."
            )

        start_index = severity_levels.index(min_severity)
        severities = severity_levels[start_index:]

    return await api_request(
        "POST",
        "/alarms/summary",
        json_body={
            "asset_ids": [asset_id],
            "time_range": {
                "start_time": start_time,
                "end_time": end_time,
            },
            "severity": severities,
            "group_by": ["alarm_name"],
            "kpis": [
                "alarm_count",
                "recurring_rate",
                "avg_ack_delay",
            ],
        },
        trace_id=trace_id,
    )
    

@mcp.tool()
async def correlate_alarms(
    asset_id: str = Field(min_length=1),
    start_time: str = Field(min_length=1),
    end_time: str = Field(min_length=1),
    lag_window_minutes: int = Field(default=15, ge=1),
    min_severity: str | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """
    Find alarm pairs that occurred close together for an asset.

    min_severity includes the selected severity and higher levels.
    A correlation does not prove that one alarm caused another.
    """

    allowed_severities = {"low", "medium", "high", "critical"}

    if min_severity is None:
        # Preserve the previous default when no filter is supplied.
        severity_threshold = "medium"
    else:
        severity_threshold = min_severity.strip().lower()

        if severity_threshold not in allowed_severities:
            raise ValueError(
                "min_severity must be low, medium, high, or critical."
            )

    return await api_request(
        "POST",
        "/alarms/correlation",
        json_body={
            "asset_ids": [asset_id],
            "time_range": {
                "start_time": start_time,
                "end_time": end_time,
            },
            "correlation_method": "cooccurrence",
            "lag_window_minutes": lag_window_minutes,
            "severity_threshold": severity_threshold,
            "min_support": 1,
        },
        trace_id=trace_id,
    )

if __name__ == "__main__":
    mcp.run(transport="stdio")