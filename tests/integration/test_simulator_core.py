from fastapi.testclient import TestClient

from apps.backend.main import app


client = TestClient(app)


def test_core_alarm_workflow(monkeypatch):
    # Use a predictable demo token for this test.
    monkeypatch.setenv("ALARM_API_TOKEN", "demo-token")

    headers = {
        "Authorization": "Bearer demo-token",
    }

    # 1. Search for the asset.
    search = client.get(
        "/assets/search",
        params={
            "query": "Boiler Feed Pump 101",
            "limit": 10,
        },
        headers=headers,
    )

    assert search.status_code == 200
    asset_id = search.json()["results"][0]["asset_id"]
    assert asset_id == "PUMP-101"

    # 2. Retrieve metadata using the returned ID.
    metadata = client.get(
        f"/assets/{asset_id}/metadata",
        headers=headers,
    )

    assert metadata.status_code == 200
    assert metadata.json()["asset_id"] == asset_id

    # 3. Retrieve active alarms for that asset.
    alarms = client.get(
        "/alarms",
        params={
            "asset_id": asset_id,
            "status": "active",
            "page": 1,
            "page_size": 50,
        },
        headers=headers,
    )

    assert alarms.status_code == 200
    alarm_list = alarms.json()["data"]
    assert len(alarm_list) > 0
    assert all(alarm["asset_id"] == asset_id for alarm in alarm_list)
    assert all(alarm["status"] == "active" for alarm in alarm_list)

    # 4. Retrieve recommendations using a returned alarm ID.
    alarm_id = alarm_list[0]["alarm_id"]

    recommendations = client.post(
        "/recommendations/operator-actions",
        json={
            "alarm_id": alarm_id,
            "include_related": True,
        },
        headers=headers,
    )

    assert recommendations.status_code == 200
    assert recommendations.json()["alarm_id"] == alarm_id


def test_rejects_missing_token(monkeypatch):
    monkeypatch.setenv("ALARM_API_TOKEN", "demo-token")

    response = client.get(
        "/assets/search",
        params={"query": "pump"},
    )

    assert response.status_code == 401


def test_alarm_filters_by_unit_and_date(monkeypatch):
    monkeypatch.setenv("ALARM_API_TOKEN", "demo-token")

    response = client.get(
        "/alarms",
        params={
            "unit": "Unit 2",
            "start_time": "2026-06-15T00:00:00Z",
            "end_time": "2026-06-15T23:59:59Z",
        },
        headers={"Authorization": "Bearer demo-token"},
    )

    assert response.status_code == 200

    alarm_ids = {
        alarm["alarm_id"]
        for alarm in response.json()["data"]
    }

    assert alarm_ids == {"ALARM-001", "ALARM-002"}