from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from apps.backend.auth import verify_token
from apps.backend.data import ALARMS, ASSETS
from apps.backend.pydantic_models import (
    ExecuteCalculationRequest,
    GenerateCalculationRequest,
)


router = APIRouter(
    tags=["Calculations"],
    dependencies=[Depends(verify_token)],
)

# Both endpoints use this same dictionary.
CALCULATIONS = {}


@router.post(
    "/calculation-code/generate",
    dependencies=[Depends(verify_token)],
)
def generate_calculation(request: GenerateCalculationRequest):
    supported_types = {
        "alarm_flood_index",
        "critical_alarm_density",
        "operator_response_efficiency",
        "nuisance_alarm_score",
    }

    if request.calculation_type not in supported_types:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported calculation type: {request.calculation_type}",
        )

    calculation_id = f"CALC-{uuid4().hex[:8]}"

    CALCULATIONS[calculation_id] = {
        "calculation_type": request.calculation_type,
        "filters": request.filters.model_dump(),
    }

    return {
        "calculation_id": calculation_id,
        "calculation_type": request.calculation_type,
        "message": "Calculation definition created.",
    }
    
@router.post(
    "/calculation-code/execute",
    dependencies=[Depends(verify_token)],
)
def execute_calculation(request: ExecuteCalculationRequest):
    # Find the calculation created by the generate endpoint.
    calculation = CALCULATIONS.get(request.calculation_id)

    if calculation is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Calculation '{request.calculation_id}' not found. "
                "Generate it again before executing."
            ),
        )

    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.filters.start_time)
        end_time = parse_time(request.filters.end_time)

        if start_time.utcoffset() is None or end_time.utcoffset() is None:
            raise ValueError("Timestamps must include a timezone.")

        if start_time > end_time:
            raise ValueError("start_time must be before end_time.")

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    asset_lookup = {
        asset["asset_id"]: asset
        for asset in ASSETS
    }

    # Filter alarms using the filters supplied to the execute request.
    matching_alarms = []

    for alarm in ALARMS:
        asset = asset_lookup.get(alarm["asset_id"])

        if asset is None:
            continue

        if request.filters.site:
            if asset["site"].lower() != request.filters.site.lower():
                continue

        if request.filters.unit:
            if asset["unit"].lower() != request.filters.unit.lower():
                continue

        alarm_time = parse_time(alarm["start_time"])

        if start_time <= alarm_time <= end_time:
            matching_alarms.append(alarm)

    calculation_type = calculation["calculation_type"]
    total = len(matching_alarms)

    if calculation_type == "critical_alarm_density":
        critical_count = sum(
            1
            for alarm in matching_alarms
            if alarm["severity"].lower() == "critical"
        )

        result = critical_count / total if total else None

        explanation = (
            "Critical alarm count divided by total alarm count."
        )

    elif calculation_type == "operator_response_efficiency":
        acknowledged_count = sum(
            1
            for alarm in matching_alarms
            if alarm.get("acknowledged_at") is not None
        )

        result = acknowledged_count / total if total else None

        explanation = (
            "Acknowledged alarm count divided by total alarm count."
        )

    elif calculation_type == "nuisance_alarm_score":
        # Count repeated events for the same asset and alarm name.
        group_counts = {}

        for alarm in matching_alarms:
            key = (alarm["asset_id"], alarm["alarm_name"])
            group_counts[key] = group_counts.get(key, 0) + 1

        repeated_events = sum(
            count - 1
            for count in group_counts.values()
            if count > 1
        )

        result = repeated_events / total if total else None

        explanation = (
            "Repeated events after the first occurrence, "
            "divided by total alarm count."
        )

    elif calculation_type == "alarm_flood_index":
        # Demo definition: fraction of alarms that belong to at least one
        # 10-minute window containing 10 or more alarms.
        sorted_alarms = sorted(
            matching_alarms,
            key=lambda alarm: parse_time(alarm["start_time"]),
        )

        flood_alarm_ids = set()

        for index, first_alarm in enumerate(sorted_alarms):
            window_start = parse_time(first_alarm["start_time"])
            window_alarms = []

            for alarm in sorted_alarms[index:]:
                minutes_apart = (
                    parse_time(alarm["start_time"]) - window_start
                ).total_seconds() / 60

                if minutes_apart > 10:
                    break

                window_alarms.append(alarm)

            if len(window_alarms) >= 10:
                flood_alarm_ids.update(
                    alarm["alarm_id"]
                    for alarm in window_alarms
                )

        result = len(flood_alarm_ids) / total if total else None

        explanation = (
            "Fraction of alarms in a 10-minute window "
            "containing at least 10 alarms."
        )

    else:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported calculation type: {calculation_type}",
        )

    return {
        "calculation_id": request.calculation_id,
        "calculation_type": calculation_type,
        "total_alarms": total,
        "result": round(result, 3) if result is not None else None,
        "explanation": explanation,
    }