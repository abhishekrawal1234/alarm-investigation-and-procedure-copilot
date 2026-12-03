from fastapi import APIRouter, Depends, HTTPException

from apps.backend.auth import verify_token
from apps.backend.data import ALARMS, ASSETS
from apps.backend.pydantic_models import RecommendationRequest


router = APIRouter(
    tags=["Recommendations"],
    dependencies=[Depends(verify_token)],
)


@router.post(
    "/recommendations/operator-actions",
)
def get_operator_recommendations(request: RecommendationRequest):
    # Find the alarm requested by the client.
    alarm = next(
        (item for item in ALARMS if item["alarm_id"] == request.alarm_id),
        None,
    )

    if alarm is None:
        raise HTTPException(
            status_code=404,
            detail=f"Alarm '{request.alarm_id}' not found",
        )

    # These are synthetic recommendations for the assignment demo.
    recommendations_by_alarm = {
        "High bearing temperature": [
            "Check the lubrication system.",
            "Inspect the cooling system.",
        ],
        "High vibration": [
            "Inspect the pump and motor for abnormal vibration.",
        ],
        "Low suction pressure": [
            "Check the suction line and available supply.",
        ],
    }

    response = {
        "alarm_id": alarm["alarm_id"],
        "alarm_name": alarm["alarm_name"],
        "recommendations": recommendations_by_alarm.get(
            alarm["alarm_name"],
            ["Review the relevant operating procedure."],
        ),
    }

    if request.include_asset_context:
        asset = next(
            (
                item
                for item in ASSETS
                if item["asset_id"] == alarm["asset_id"]
            ),
            None,
        )
        response["asset_context"] = asset

    if request.include_related:
        asset = next(
            (
                item
                for item in ASSETS
                if item["asset_id"] == alarm["asset_id"]
            ),
            None,
        )
        response["related_assets"] = (
            asset.get("related_assets", []) if asset else []
        )

    if request.include_historical_pattern:
        similar_alarms = [
            item
            for item in ALARMS
            if item["asset_id"] == alarm["asset_id"]
            and item["alarm_name"] == alarm["alarm_name"]
        ]
        response["historical_pattern"] = {
            "matching_alarm_count": len(similar_alarms)
        }

    return response