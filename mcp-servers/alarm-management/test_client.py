import asyncio
import json
import sys
from pathlib import Path
import argparse

# Allow this script to import from the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from apps.backend.answer_generator import generate_answer
from rag.retrieval.search import retrieve

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SERVER_PATH = Path(__file__).with_name("server.py")


def read_tool_result(result):
    """Read a structured MCP result, with a JSON text fallback."""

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
        raise RuntimeError("MCP tool returned no readable content.")

    return json.loads(text_blocks[0])


async def main(asset_name: str):
    server_parameters = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_PATH)],
    )

    async with stdio_client(server_parameters) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 1. Discover the tools exposed by the MCP server.
            discovered = await session.list_tools()

            print("\nDiscovered MCP tools:")

            for tool in discovered.tools:
                print(f"- {tool.name}: {tool.description}")

            # 2. Search for the asset through MCP.
            search_result = await session.call_tool(
                "search_assets",
                arguments={
                    "query": asset_name,
                    "limit": 10,
                    "trace_id": "demo-investigation-001",
                },
            )

            assets = read_tool_result(search_result)
            results = assets.get("results", [])

            if not results:
                print("\nNo matching asset found.")
                return

            # 3. Pass the returned asset ID to the alarm tool.
            asset_id = results[0]["asset_id"]

            print(f"\nFound asset: {asset_id}")

            alarm_result = await session.call_tool(
                "get_alarms",
                arguments={
                    "asset_id": asset_id,
                    "status": "active",
                    "start_time": "2026-09-04T00:00:00Z",
                    "end_time": "2026-12-03T23:59:59Z",
                    "min_severity": "critical",
                    "trace_id": "demo-investigation-001",
                },
            )

            alarms = read_tool_result(alarm_result)

            print("\nActive alarms:")
            print(json.dumps(alarms, indent=2))

            # 4. Get a summary for the same asset.
            summary_result = await session.call_tool(
                "get_alarm_summary",
                arguments={
                    "asset_id": asset_id,
                    "start_time": "2026-09-04T00:00:00Z",
                    "end_time": "2026-12-03T23:59:59Z",
                    "min_severity": "critical",
                    "trace_id": "demo-investigation-001",
                },
            )

            summary = read_tool_result(summary_result)

            print("\nAlarm summary:")
            print(json.dumps(summary, indent=2))

            # 5. Find alarms that occurred close together.
            correlation_result = await session.call_tool(
                "correlate_alarms",
                arguments={
                    "asset_id": asset_id,
                    "start_time": "2026-09-04T00:00:00Z",
                    "end_time": "2026-12-03T23:59:59Z",
                    "lag_window_minutes": 15,
                    "min_severity": "critical",
                    "trace_id": "demo-investigation-001",
                },
            )

            correlations = read_tool_result(correlation_result)

            print("\nAlarm correlations:")
            print(json.dumps(correlations, indent=2))

            # 6. Use the first active alarm ID for recommendations.
            active_alarms = alarms.get("data", [])

            if active_alarms:
                alarm_id = active_alarms[0]["alarm_id"]

                recommendation_result = await session.call_tool(
                    "get_operator_recommendations",
                    arguments={
                        "alarm_id": alarm_id,
                        "trace_id": "demo-investigation-001",
                    },
                )

                recommendations = read_tool_result(recommendation_result)

                print("\nOperator recommendations:")
                print(json.dumps(recommendations, indent=2))
                
            # Stop if the API returned no active alarms.
            if not active_alarms:
                print("\nNo active alarms found for this asset.")
                return

            # 7. Search procedure documents using the alarm names.
            alarm_names = [
                alarm["alarm_name"]
                for alarm in active_alarms
            ]

            search_query = (
                f"{results[0]['name']} "
                + " ".join(alarm_names)
                + " maintenance operating procedure"
            )

            print("\nSearching documents for:")
            print(search_query)

            documents = retrieve(
                query=search_query,
                limit=3,
            )

            print("\nRetrieved document sources:")

            for number, document in enumerate(documents, start=1):
                print(
                    f"[{number}] {document['citation']} "
                    f"(score: {document['score']})"
                )

            # 8. Give Gemini both MCP data and retrieved passages.
            alarm_data = {
                "asset": results[0],
                "active_alarms": alarms,
                "summary": summary,
                "correlations": correlations,
                "recommendations": recommendations,
            }

            question = (
                f"Investigate the active alarms for {results[0]['name']}. "
                "Summarize the alarms, describe possible contributing "
                "factors, and compare the API recommendations with the "
                "retrieved maintenance guidance."
            )

            answer = generate_answer(
                question=question,
                documents=documents,
                alarm_data=alarm_data,
            )

            print("\nCombined investigation:")
            print(answer)



if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--asset",
        default="Boiler Feed Pump 101",
        help="Name of the asset to investigate",
    )

    args = parser.parse_args()

    asyncio.run(main(args.asset))