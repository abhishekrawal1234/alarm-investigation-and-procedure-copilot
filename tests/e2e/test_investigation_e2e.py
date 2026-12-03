import asyncio
from datetime import datetime, timezone

from apps.backend.investigation import investigate


def test_pump_investigation_combines_mcp_and_rag():
    result = asyncio.run(
        investigate(
            asset_name="Boiler Feed Pump 101",
            question=(
                "Investigate active alarms and compare "
                "recommendations with the manual."
            ),
            start_time=datetime(
                2026, 5, 1, tzinfo=timezone.utc
            ),
            end_time=datetime(
                2026, 7, 1, 23, 59, 59, tzinfo=timezone.utc
            ),
        )
    )

    # Asset and alarms came through the investigation.
    assert result["asset"]["asset_id"] == "PUMP-101"

    alarm_ids = {
        alarm["alarm_id"]
        for alarm in result["alarms"]["data"]
    }

    assert {"ALARM-001", "ALARM-002"} <= alarm_ids

    # Check that key MCP tools were invoked successfully.
    successful_tools = {
        item["tool"]
        for item in result["trace"]
        if item["status"] == "success"
    }

    assert "search_assets" in successful_tools
    assert "get_alarms" in successful_tools
    assert "get_alarm_summary" in successful_tools

    # Check that document evidence was retrieved.
    assert result["documents"]

    assert any(
        document["document"] == "pump_maintenance.md"
        for document in result["documents"]
    )

    # Check that Generation Model (Gemini) produced an answer.
    assert result["answer"].strip()

    # Check that the answer includes a document citation.
    assert "[1]" in result["answer"]


def test_no_active_alarms_in_selected_period():
    result = asyncio.run(
        investigate(
            asset_name="Boiler Feed Pump 101",
            question="Investigate active alarms.",
            start_time=datetime(
                2026, 5, 1, tzinfo=timezone.utc
            ),
            end_time=datetime(
                2026, 5, 31, 23, 59, 59, tzinfo=timezone.utc
            ),
        )
    )

    assert result["alarms"]["total"] == 0
    assert result["documents"] == []
    assert "selected period" in result["answer"]
    


def test_historical_alarm_without_active_alarm():
    result = asyncio.run(
        investigate(
            asset_name="Boiler Feed Pump 101",
            question=(
                "Investigate historical alarms and find "
                "the relevant maintenance guidance."
            ),
            start_time=datetime(
                2026, 6, 10, tzinfo=timezone.utc
            ),
            end_time=datetime(
                2026, 6, 10, 23, 59, 59, tzinfo=timezone.utc
            ),
        )
    )

    # No currently active alarms started on June 10.
    assert result["alarms"]["total"] == 0

    # The historical summary still contains an alarm.
    assert result["summary"]["total_alarms"] == 1

    assert any(
        group["alarm_name"] == "High bearing temperature"
        for group in result["summary"]["groups"]
    )

    # The workflow continued to document retrieval and generation.
    assert result["documents"]

    assert any(
        document["section"] == "High bearing temperature"
        for document in result["documents"]
    )

    assert result["answer"].strip()