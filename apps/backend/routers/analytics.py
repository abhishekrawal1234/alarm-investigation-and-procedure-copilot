from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from apps.backend.auth import verify_token
from apps.backend.data import ALARMS, ASSETS
from apps.backend.pydantic_models import (
    AlarmSummaryRequest,
    AlarmTrendsRequest,
    CorrelationRequest,
    FloodAnalysisRequest,
    PriorityScoreRequest,
    RationalizationRequest,
)


router = APIRouter(
    tags=["Analytics"],
    dependencies=[Depends(verify_token)],
)



@router.post(
    "/alarms/summary",
    dependencies=[Depends(verify_token)],
)
def get_alarm_summary(request: AlarmSummaryRequest):
    if request.group_by != ["alarm_name"]:
        raise HTTPException(
            status_code=400,
            detail="Currently, only group_by=['alarm_name'] is supported.",
        )

    supported_kpis = {"alarm_count", "recurring_rate", "avg_ack_delay"}
    unsupported = set(request.kpis) - supported_kpis

    if unsupported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported KPIs: {', '.join(sorted(unsupported))}",
        )

    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.time_range.start_time)
        end_time = parse_time(request.time_range.end_time)

        if start_time.utcoffset() is None or end_time.utcoffset() is None:
            raise ValueError("Timestamps must include a timezone.")

        if start_time > end_time:
            raise ValueError("start_time must be before end_time.")

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    grouped_alarms = {}

    for alarm in ALARMS:
        if request.asset_ids and alarm["asset_id"] not in request.asset_ids:
            continue

        if request.severity and alarm["severity"] not in request.severity:
            continue

        alarm_start = parse_time(alarm["start_time"])

        if not start_time <= alarm_start <= end_time:
            continue

        name = alarm["alarm_name"]
        grouped_alarms.setdefault(name, []).append(alarm)

    groups = []

    for alarm_name, alarms in grouped_alarms.items():
        count = len(alarms)
        group = {"alarm_name": alarm_name}

        if "alarm_count" in request.kpis:
            group["alarm_count"] = count

        if "recurring_rate" in request.kpis:
            group["recurring_rate"] = round((count - 1) / count, 2)

        if "avg_ack_delay" in request.kpis:
            delays = []

            for alarm in alarms:
                acknowledged_at = alarm.get("acknowledged_at")

                if acknowledged_at:
                    delay = (
                        parse_time(acknowledged_at)
                        - parse_time(alarm["start_time"])
                    ).total_seconds() / 60

                    delays.append(delay)

            group["avg_ack_delay"] = (
                round(sum(delays) / len(delays), 2)
                if delays
                else None
            )

        groups.append(group)

    return {
        "groups": groups,
        "total_alarms": sum(len(alarms) for alarms in grouped_alarms.values()),
    }
    
@router.post(
    "/alarms/correlation",
    dependencies=[Depends(verify_token)],
)
def correlate_alarms(request: CorrelationRequest):
    if request.correlation_method != "cooccurrence":
        raise HTTPException(
            status_code=400,
            detail="Only the cooccurrence method is supported.",
        )

    severity_levels = {
        "low": 1,
        "medium": 2,
        "high": 3,
        "critical": 4,
    }

    threshold = severity_levels.get(request.severity_threshold.lower())

    if threshold is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid severity threshold.",
        )

    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.time_range.start_time)
        end_time = parse_time(request.time_range.end_time)

        if start_time.utcoffset() is None or end_time.utcoffset() is None:
            raise ValueError("Timestamps must include a timezone.")

        if start_time > end_time:
            raise ValueError("start_time must be before end_time.")

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    matching_alarms = []

    for alarm in ALARMS:
        if alarm["asset_id"] not in request.asset_ids:
            continue

        if severity_levels.get(alarm["severity"].lower(), 0) < threshold:
            continue

        alarm_time = parse_time(alarm["start_time"])

        if start_time <= alarm_time <= end_time:
            matching_alarms.append(alarm)

    # Group matching event pairs by their two alarm names.
    pairs_by_type = {}

    for i, first in enumerate(matching_alarms):
        for second in matching_alarms[i + 1:]:
            difference = abs(
                (
                    parse_time(first["start_time"])
                    - parse_time(second["start_time"])
                ).total_seconds()
            ) / 60

            if difference <= request.lag_window_minutes:
                pair_type = tuple(
                    sorted([first["alarm_name"], second["alarm_name"]])
                )

                pairs_by_type.setdefault(pair_type, []).append(
                    {
                        "alarm_ids": [
                            first["alarm_id"],
                            second["alarm_id"],
                        ],
                        "time_difference_minutes": round(difference, 2),
                    }
                )

    correlations = []

    for alarm_names, event_pairs in pairs_by_type.items():
        if len(event_pairs) < request.min_support:
            continue

        correlations.append(
            {
                "alarm_names": list(alarm_names),
                "support": len(event_pairs),
                "event_pairs": event_pairs,
            }
        )

    return {
        "correlation_method": request.correlation_method,
        "lag_window_minutes": request.lag_window_minutes,
        "correlations": correlations,
    }
    
@router.post(
    "/alarms/priority-score",
    dependencies=[Depends(verify_token)],
)
def calculate_priority_score(request: PriorityScoreRequest):
    # Find the alarm.
    alarm = next(
        (item for item in ALARMS if item["alarm_id"] == request.alarm_id),
        None,
    )

    if alarm is None:
        raise HTTPException(
            status_code=404,
            detail=f"Alarm '{request.alarm_id}' not found",
        )

    # Demo scores: the assignment does not specify a formula.
    severity_scores = {
        "low": 10,
        "medium": 30,
        "high": 60,
        "critical": 80,
    }

    severity = alarm["severity"].lower()

    if severity not in severity_scores:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported severity: {alarm['severity']}",
        )

    severity_score = severity_scores[severity]
    active_bonus = 20 if alarm["status"].lower() == "active" else 0
    total_score = severity_score + active_bonus

    return {
        "alarm_id": alarm["alarm_id"],
        "alarm_name": alarm["alarm_name"],
        "priority_score": total_score,
        "factors": {
            "severity": alarm["severity"],
            "severity_score": severity_score,
            "status": alarm["status"],
            "active_bonus": active_bonus,
        },
    }

@router.post(
    "/alarms/trends",
    dependencies=[Depends(verify_token)],
)
def get_alarm_trends(request: AlarmTrendsRequest):
    if request.bucket != "daily":
        raise HTTPException(
            status_code=400,
            detail="Currently, only the daily bucket is supported.",
        )

    supported_metrics = {"alarm_count", "avg_ack_delay"}
    unsupported = set(request.metrics) - supported_metrics

    if unsupported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported metrics: {', '.join(sorted(unsupported))}",
        )

    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.time_range.start_time)
        end_time = parse_time(request.time_range.end_time)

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

    alarms_by_day = {}

    for alarm in ALARMS:
        if request.asset_ids and alarm["asset_id"] not in request.asset_ids:
            continue

        asset = asset_lookup.get(alarm["asset_id"])

        if request.site and (
            not asset
            or asset["site"].lower() != request.site.lower()
        ):
            continue

        alarm_start = parse_time(alarm["start_time"])

        if not start_time <= alarm_start <= end_time:
            continue

        # The sample alarm timestamps use UTC.
        day = alarm_start.date().isoformat()
        alarms_by_day.setdefault(day, []).append(alarm)

    trends = []

    for day, alarms in sorted(alarms_by_day.items()):
        row = {"date": day}

        if "alarm_count" in request.metrics:
            row["alarm_count"] = len(alarms)

        if "avg_ack_delay" in request.metrics:
            delays = []

            for alarm in alarms:
                acknowledged_at = alarm.get("acknowledged_at")

                if acknowledged_at:
                    delay = (
                        parse_time(acknowledged_at)
                        - parse_time(alarm["start_time"])
                    ).total_seconds() / 60

                    delays.append(delay)

            row["avg_ack_delay"] = (
                round(sum(delays) / len(delays), 2)
                if delays
                else None
            )

        trends.append(row)

    return {
        "bucket": "daily",
        "trends": trends,
    }
    
@router.post(
    "/alarms/flood-analysis",
    dependencies=[Depends(verify_token)],
)
def analyze_alarm_flood(request: FloodAnalysisRequest):
    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.time_range.start_time)
        end_time = parse_time(request.time_range.end_time)

        if start_time.utcoffset() is None or end_time.utcoffset() is None:
            raise ValueError("Timestamps must include a timezone.")

        if start_time > end_time:
            raise ValueError("start_time must be before end_time.")

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Find the assets belonging to the requested unit.
    unit_asset_ids = {
        asset["asset_id"]
        for asset in ASSETS
        if asset["unit"].lower() == request.unit.lower()
    }

    # Find the alarms for those assets in the requested time range.
    matching_alarms = []

    for alarm in ALARMS:
        if alarm["asset_id"] not in unit_asset_ids:
            continue

        alarm_time = parse_time(alarm["start_time"])

        if start_time <= alarm_time <= end_time:
            matching_alarms.append(alarm)

    matching_alarms.sort(
        key=lambda alarm: parse_time(alarm["start_time"])
    )

    flood_windows = []

    # Start a rolling window at each alarm.
    for index, first_alarm in enumerate(matching_alarms):
        window_start = parse_time(first_alarm["start_time"])
        window_alarms = []

        for alarm in matching_alarms[index:]:
            alarm_time = parse_time(alarm["start_time"])

            difference = (
                alarm_time - window_start
            ).total_seconds() / 60

            if difference > request.rolling_window_minutes:
                break

            window_alarms.append(alarm)

        if len(window_alarms) >= request.threshold_count:
            flood_windows.append(
                {
                    "start": first_alarm["start_time"],
                    "end": window_alarms[-1]["start_time"],
                    "alarm_count": len(window_alarms),
                    "alarm_ids": [
                        alarm["alarm_id"]
                        for alarm in window_alarms
                    ],
                }
            )

    return {
        "unit": request.unit,
        "threshold_count": request.threshold_count,
        "rolling_window_minutes": request.rolling_window_minutes,
        "flood_windows": flood_windows,
    }
    
@router.post(
    "/alarms/rationalization-candidates",
    dependencies=[Depends(verify_token)],
)
def get_rationalization_candidates(request: RationalizationRequest):
    if (
        request.recurrence_threshold is None
        and request.stale_minutes_threshold is None
    ):
        raise HTTPException(
            status_code=400,
            detail="Provide at least one threshold.",
        )

    def parse_time(value: str) -> datetime:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    try:
        start_time = parse_time(request.time_range.start_time)
        end_time = parse_time(request.time_range.end_time)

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

    matching_alarms = []

    for alarm in ALARMS:
        asset = asset_lookup.get(alarm["asset_id"])

        if asset is None:
            continue

        if request.asset_ids and alarm["asset_id"] not in request.asset_ids:
            continue

        if request.site and asset["site"].lower() != request.site.lower():
            continue

        if request.unit and asset["unit"].lower() != request.unit.lower():
            continue

        alarm_start = parse_time(alarm["start_time"])

        if start_time <= alarm_start <= end_time:
            matching_alarms.append(alarm)

    candidates = []

    # Find repeated alarms for each asset and alarm name.
    if request.recurrence_threshold is not None:
        groups = {}

        for alarm in matching_alarms:
            key = (alarm["asset_id"], alarm["alarm_name"])
            groups.setdefault(key, []).append(alarm)

        for (asset_id, alarm_name), alarms in groups.items():
            if len(alarms) >= request.recurrence_threshold:
                candidates.append(
                    {
                        "type": "recurring",
                        "asset_id": asset_id,
                        "alarm_name": alarm_name,
                        "occurrences": len(alarms),
                        "alarm_ids": [
                            alarm["alarm_id"] for alarm in alarms
                        ],
                    }
                )

    # Find alarms that are active and old as of the end of the range.
    if request.stale_minutes_threshold is not None:
        for alarm in matching_alarms:
            if alarm["status"].lower() != "active":
                continue

            age_minutes = (
                end_time - parse_time(alarm["start_time"])
            ).total_seconds() / 60

            if age_minutes >= request.stale_minutes_threshold:
                candidates.append(
                    {
                        "type": "stale",
                        "alarm_id": alarm["alarm_id"],
                        "asset_id": alarm["asset_id"],
                        "alarm_name": alarm["alarm_name"],
                        "age_minutes": round(age_minutes, 2),
                    }
                )

    return {
        "candidates": candidates,
        "total_candidates": len(candidates),
    }
    


@router.get(
    "/analytics/kpi-definitions",
    dependencies=[Depends(verify_token)],
)
def get_kpi_definitions():
    return {
        "kpis": [
            {
                "name": "alarm_count",
                "description": (
                    "Number of alarm events in the selected period."
                ),
                "unit": "alarms",
            },
            {
                "name": "recurring_rate",
                "description": (
                    "For an alarm group, the proportion of events "
                    "after the first occurrence."
                ),
                "unit": "ratio",
            },
            {
                "name": "avg_ack_delay",
                "description": (
                    "Average time between an alarm starting and "
                    "being acknowledged."
                ),
                "unit": "minutes",
            },
        ]
    }
    
