from fastapi import APIRouter, Depends, HTTPException, Query

from apps.backend.auth import verify_token
from apps.backend.data import ASSETS


router = APIRouter(
    tags=["Assets"],
    dependencies=[Depends(verify_token)],
)


@router.get("/assets/search")
def search_assets(
    query: str = Query(..., min_length=1),
    limit: int = Query(10, ge=1, le=100),
):
    matching_assets = []

    for asset in ASSETS:
        if query.lower() in asset["name"].lower():
            matching_assets.append(asset)

    return {
        "results": matching_assets[:limit]
    }


@router.get("/assets/{asset_id}/metadata")
def get_asset_metadata(asset_id: str):
    for asset in ASSETS:
        if asset["asset_id"] == asset_id:
            return asset

    raise HTTPException(
        status_code=404,
        detail=f"Asset '{asset_id}' not found",
    )