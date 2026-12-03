import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from apps.backend.answer_generator import generate_answer
from rag.retrieval.search import retrieve


import os



PROJECT_ROOT = Path(__file__).resolve().parents[2]

MCP_SERVER_PATH = (
    PROJECT_ROOT
    / "mcp-servers"
    / "alarm-management"
    / "server.py"
)


def read_tool_result(result):
    """Read structured MCP output or parse JSON text output."""
    if result.isError:
        error_text = " ".join(
            getattr(block, "text", "")
            for block in result.content
        )

        raise RuntimeError(f"MCP tool failed: {error_text}")

    if result.structuredContent is not None:
        return result.structuredContent

    text_blocks = [
        block.text
        for block in result.content
        if getattr(block, "type", None) == "text"
    ]

    if not text_blocks:
        raise RuntimeError("MCP tool returned no readable result.")

    return json.loads(text_blocks[0])


async def investigate(
    asset_name: str,
    question: str,
    start_time: datetime,
    end_time: datetime,
    min_severity: str | None = None,
) -> dict:
    """Investigate an asset using MCP tools and document retrieval."""

    if not asset_name.strip():
        raise ValueError("Enter an asset name.")

    if not question.strip():
        raise ValueError("Enter a question.")

    if start_time.utcoffset() is None or end_time.utcoffset() is None:
        raise ValueError("Start and end times must include a timezone.")

    if start_time > end_time:
        raise ValueError("Start date must be before the end date.")

    trace_id = f"investigation-{uuid4().hex[:12]}"

    start_iso = start_time.astimezone(timezone.utc).isoformat()
    end_iso = end_time.astimezone(timezone.utc).isoformat()

    trace = []

    server_parameters = StdioServerParameters(
        command=sys.executable,
        args=[str(MCP_SERVER_PATH)],
        env=os.environ.copy(),
    )

    async with stdio_client(server_parameters) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Discover the tools provided by the MCP server.
            discovered = await session.list_tools()

            tool_names = [
                tool.name
                for tool in discovered.tools
            ]

            required_tools = {
                "search_assets",
                "get_asset_metadata",
                "get_alarms",
                "get_alarm_summary",
                "correlate_alarms",
                "get_operator_recommendations",
            }

            missing_tools = required_tools - set(tool_names)

            if missing_tools:
                raise RuntimeError(
                    "MCP tools are unavailable: "
                    + ", ".join(sorted(missing_tools))
                )

            async def call_tool(name: str, arguments: dict) -> dict:
                """Call an MCP tool and record its request and result."""
                try:
                    result = await session.call_tool(
                        name,
                        arguments=arguments,
                    )

                    data = read_tool_result(result)

                    trace.append(
                        {
                            "tool": name,
                            "status": "success",
                            "arguments": arguments,
                            "result": data,
                        }
                    )

                    return data

                except Exception as exc:
                    trace.append(
                        {
                            "tool": name,
                            "status": "error",
                            "arguments": arguments,
                            "error": str(exc),
                        }
                    )

                    raise

            # 1. Find the asset.
            search = await call_tool(
                "search_assets",
                {
                    "query": asset_name,
                    "limit": 10,
                    "trace_id": trace_id,
                },
            )

            matches = search.get("results", [])

            if not matches:
                raise ValueError(
                    f"No asset found for '{asset_name}'."
                )

            if len(matches) > 1:
                names = ", ".join(
                    item["name"]
                    for item in matches
                )

                raise ValueError(
                    f"Multiple assets matched: {names}. "
                    "Enter a more specific asset name."
                )

            asset = matches[0]
            asset_id = asset["asset_id"]

            # 2. Get asset metadata through MCP.
            metadata = await call_tool(
                "get_asset_metadata",
                {
                    "asset_id": asset_id,
                    "trace_id": trace_id,
                },
            )

            # 3. Get active alarms that started within the selected range.
            alarms = await call_tool(
                "get_alarms",
                {
                    "asset_id": asset_id,
                    "status": "active",
                    "page": 1,
                    "page_size": 50,
                    "start_time": start_iso,
                    "end_time": end_iso,
                    "min_severity": min_severity,
                    "trace_id": trace_id,
                },
            )

            active_alarms = alarms.get("data", [])

            # 4. Summarize alarms for the selected period.
            summary = await call_tool(
                "get_alarm_summary",
                {
                    "asset_id": asset_id,
                    "start_time": start_iso,
                    "end_time": end_iso,
                    "min_severity": min_severity,
                    "trace_id": trace_id,
                },
            )

            # 5. Check for alarm events close together in time.
            correlations = await call_tool(
                "correlate_alarms",
                {
                    "asset_id": asset_id,
                    "start_time": start_iso,
                    "end_time": end_iso,
                    "min_severity": min_severity,
                    "lag_window_minutes": 15,
                    "trace_id": trace_id,
                },
            )

            # 6. Get recommendations for each matching active alarm.
            recommendations = []

            for alarm in active_alarms:
                result = await call_tool(
                    "get_operator_recommendations",
                    {
                        "alarm_id": alarm["alarm_id"],
                        "trace_id": trace_id,
                    },
                )

                recommendations.append(result)

    historical_groups = summary.get("groups", [])

    # Stop if neither active alarms nor summary records were found.
    if not active_alarms and not historical_groups:
        severity_text = (
            f" with minimum severity **{min_severity}**"
            if min_severity
            else ""
        )

        return {
            "answer": (
                f"No matching active alarms or alarm summary records "
                f"were found for **{asset['name']}**{severity_text} "
                f"in the selected period: {start_iso} to {end_iso}.\n\n"
                "This does not establish whether other alarms are "
                "currently active outside those filters."
            ),
            "asset": asset,
            "metadata": metadata,
            "alarms": alarms,
            "summary": summary,
            "correlations": correlations,
            "recommendations": recommendations,
            "documents": [],
            "discovered_tools": tool_names,
            "trace": trace,
            "trace_id": trace_id,
        }

    # 7. Use active alarm names for document retrieval.
    alarm_names = [
        alarm["alarm_name"]
        for alarm in active_alarms
    ]

    # If no active alarms match, use the historical summary.
    if not alarm_names:
        alarm_names = [
            group["alarm_name"]
            for group in historical_groups
            if group.get("alarm_name")
        ]

    search_query = (
        f"{asset['name']} "
        + " ".join(alarm_names)
        + f" {question}"
    )

    # Pinecone calls are synchronous in the current implementation.
    documents = await asyncio.to_thread(
        retrieve,
        search_query,
        limit=3,
        asset_type=metadata.get("asset_type"),
    )

    # Supply the selected filter and time range to the generation model.
    alarm_data = {
        "asset": asset,
        "metadata": metadata,
        "active_alarms": alarms,
        "summary": summary,
        "correlations": correlations,
        "recommendations": recommendations,
        "min_severity": min_severity,
        "summary_time_range": {
            "start_time": start_iso,
            "end_time": end_iso,
        },
    }

    answer = await asyncio.to_thread(
        generate_answer,
        question,
        documents,
        alarm_data,
    )

    return {
        "answer": answer,
        "asset": asset,
        "metadata": metadata,
        "alarms": alarms,
        "summary": summary,
        "correlations": correlations,
        "recommendations": recommendations,
        "documents": documents,
        "discovered_tools": tool_names,
        "trace": trace,
        "trace_id": trace_id,
    }