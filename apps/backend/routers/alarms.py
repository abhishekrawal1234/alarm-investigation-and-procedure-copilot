from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from apps.backend.auth import verify_token
from apps.backend.data import ALARMS, ASSETS


router = APIRouter(
    tags=["Alarms"],
    dependencies=[Depends(verify_token)],
)


@router.get("/alarms")
def get_alarms(
    asset_id: str | None = None,
    status: str | None = None,
    site: str | None = None,
    unit: str | None = None,
    min_severity: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    sort_by: str = "start_time",
    sort_order: str = "desc",
):
    # Check that timestamps include a timezone.
    if start_time is not None and start_time.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="start_time must include a timezone, such as Z.",
        )

    if end_time is not None and end_time.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="end_time must include a timezone, such as Z.",
        )

    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=422,
            detail="start_time must be before or equal to end_time.",
        )

    if sort_by != "start_time":
        raise HTTPException(
            status_code=400,
            detail="Only sorting by start_time is supported.",
        )

    if sort_order not in ("asc", "desc"):
        raise HTTPException(
            status_code=400,
            detail="sort_order must be 'asc' or 'desc'.",
        )

    # Higher numbers represent higher severity.
    severity_levels = {
        "low": 1,
        "medium": 2,
        "high": 3,
        "critical": 4,
    }

    if min_severity is not None:
        min_severity = min_severity.strip().lower()

        if min_severity not in severity_levels:
            raise HTTPException(
                status_code=400,
                detail=(
                    "min_severity must be low, medium, "
                    "high, or critical."
                ),
            )

    # Map each asset ID to its asset data.
    asset_lookup = {
        asset["asset_id"]: asset
        for asset in ASSETS
    }

    matching_alarms = []

    for alarm in ALARMS:
        asset = asset_lookup.get(alarm["asset_id"])

        if asset is None:
            continue

        if asset_id and alarm["asset_id"] != asset_id:
            continue

        if status and alarm["status"].lower() != status.lower():
            continue

        if site and asset["site"].lower() != site.lower():
            continue

        if unit and asset["unit"].lower() != unit.lower():
            continue

        # Include only alarms at or above the requested severity.
        if min_severity:
            alarm_level = severity_levels.get(
                alarm["severity"].lower(),
                0,
            )

            if alarm_level < severity_levels[min_severity]:
                continue

        alarm_time = datetime.fromisoformat(
            alarm["start_time"].replace("Z", "+00:00")
        ).astimezone(timezone.utc)

        if start_time and alarm_time < start_time:
            continue

        if end_time and alarm_time > end_time:
            continue

        matching_alarms.append(alarm)

    matching_alarms.sort(
        key=lambda alarm: datetime.fromisoformat(
            alarm["start_time"].replace("Z", "+00:00")
        ),
        reverse=(sort_order == "desc"),
    )

    total = len(matching_alarms)
    start_index = (page - 1) * page_size
    end_index = start_index + page_size

    return {
        "data": matching_alarms[start_index:end_index],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/alarms/{alarm_id}")
def get_alarm_by_id(alarm_id: str):
    for alarm in ALARMS:
        if alarm["alarm_id"] == alarm_id:
            return alarm

    raise HTTPException(
        status_code=404,
        detail=f"Alarm '{alarm_id}' not found",
    )