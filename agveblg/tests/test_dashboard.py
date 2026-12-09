import pytest
import requests

from unittest.mock import MagicMock

from dashboard import api_client

from dashboard.metrics import (
    DEVICE_IDS,
    build_fleet_rows,
    fleet_summary,
    status_distribution,
    version_distribution,
    filter_history
)


# Test icin cihaz raporu olustur
def make_device(
        device_id,
        current_version=3,
        status="success"):

    return {
        "device_id": device_id,
        "current_version": current_version,
        "target_version": 3,
        "status": status,
        "message": "Test raporu",
        "timestamp": "2026-11-28T15:00:00+00:00"
    }


# Test icin rollout politikasi olustur
def make_rollout(percentage=100):

    count = percentage // 10

    return {
        "active": True,
        "version": 3,
        "percentage": percentage,
        "eligible_devices": list(
            DEVICE_IDS[:count]
        )
    }


# ==================================================
# TEST 1: Basarili API baglantisi
# ==================================================

def test_successful_api_request(monkeypatch):

    response = MagicMock()

    response.status_code = 200

    response.json.return_value = {
        "status": "online"
    }

    get_mock = MagicMock(
        return_value=response
    )

    monkeypatch.setattr(
        api_client.requests,
        "get",
        get_mock
    )

    result = api_client.get_json("/")

    assert result["status"] == "online"

    assert get_mock.call_args.kwargs[
        "allow_redirects"
    ] is False

    print("API baglantisi basarili.")


# ==================================================
# TEST 2-6: API hata senaryolari
# ==================================================

@pytest.mark.parametrize("scenario", [
    "http_error",
    "connection_error",
    "invalid_json",
    "invalid_structure",
    "redirect"
])
def test_api_errors(monkeypatch, scenario):

    response = MagicMock()

    response.status_code = 200

    response.json.return_value = {
        "status": "online"
    }

    get_mock = MagicMock(
        return_value=response
    )

    if scenario == "http_error":

        response.status_code = 404

        response.raise_for_status.side_effect = (
            requests.HTTPError("404 Not Found")
        )

    elif scenario == "connection_error":

        get_mock.side_effect = (
            requests.ConnectionError(
                "Sunucu kapali."
            )
        )

    elif scenario == "invalid_json":

        response.json.side_effect = (
            ValueError("Gecersiz JSON")
        )

    elif scenario == "invalid_structure":

        response.json.return_value = [
            "invalid",
            "response"
        ]

    elif scenario == "redirect":

        response.status_code = 302

    monkeypatch.setattr(
        api_client.requests,
        "get",
        get_mock
    )

    with pytest.raises(
            api_client.DashboardAPIError):

        api_client.get_json("/devices")

    print(f"{scenario} hatasi yakalandi.")


# ==================================================
# TEST 7: Panel verilerini yukle
# ==================================================

def test_load_dashboard(monkeypatch):

    test_devices = [
        make_device("Canary-01")
    ]

    responses = {
        "/": {
            "status": "online",
            "api_version": "1.1.0"
        },
        "/versions": {
            "versions": [1, 2, 3]
        },
        "/rollout": make_rollout(10),
        "/devices": {
            "devices": test_devices
        },
        "/history?limit=500": {
            "history": test_devices
        }
    }

    def fake_get_json(
            endpoint,
            server_url=None):

        return responses[endpoint]

    monkeypatch.setattr(
        api_client,
        "get_json",
        fake_get_json
    )

    result = api_client.load_dashboard()

    assert result["server"]["status"] == "online"

    assert result["versions"] == [1, 2, 3]

    assert result["rollout"]["percentage"] == 10

    assert len(result["devices"]) == 1

    assert len(result["history"]) == 1

    print("Panel verileri yuklendi.")


# ==================================================
# TEST 8: Gecersiz cihaz raporu
# ==================================================

def test_invalid_dashboard_data(monkeypatch):

    responses = {
        "/": {
            "status": "online"
        },
        "/versions": {
            "versions": [1, 2, 3]
        },
        "/rollout": make_rollout(10),
        "/devices": {
            "devices": [
                {
                    "device_id": "Canary-01",
                    "current_version": "invalid",
                    "status": "success"
                }
            ]
        },
        "/history?limit=500": {
            "history": []
        }
    }

    def fake_get_json(
            endpoint,
            server_url=None):

        return responses[endpoint]

    monkeypatch.setattr(
        api_client,
        "get_json",
        fake_get_json
    )

    with pytest.raises(
            api_client.DashboardAPIError):

        api_client.load_dashboard()

    print("Gecersiz cihaz verisi reddedildi.")


# ==================================================
# TEST 9: Henuz rapor bulunmuyor
# ==================================================

def test_empty_fleet():

    rollout = {
        "active": False,
        "version": None,
        "percentage": 0,
        "eligible_devices": []
    }

    result = fleet_summary(
        [],
        rollout
    )

    assert result["total_devices"] == 10

    assert result["reported_devices"] == 0

    assert result["updated_devices"] == 0

    assert result["healthy_devices"] == 0

    assert result["progress"] == 0

    rows = build_fleet_rows(
        [],
        rollout
    )

    assert len(rows) == 10

    assert all(
        row["status"] == "not_reported"
        for row in rows
    )

    print("Bos filo dogru gosterildi.")


# ==================================================
# TEST 10: Kismi dagitim
# ==================================================

def test_partial_rollout():

    devices = [
        make_device("Canary-01"),
        make_device("Canary-02"),
        make_device(
            "Canary-03",
            current_version=1,
            status="rejected"
        )
    ]

    result = fleet_summary(
        devices,
        make_rollout(30)
    )

    assert result["eligible_devices"] == 3

    assert result["updated_devices"] == 2

    assert result["healthy_devices"] == 2

    assert result["rejected_devices"] == 1

    assert result["progress"] == 20

    print("Kismi dagitim dogru hesaplandi.")


# ==================================================
# TEST 11: Tamamlanan dagitim
# ==================================================

def test_complete_fleet():

    devices = []

    for index, device_id in enumerate(
            DEVICE_IDS):

        status = (
            "no_update"
            if index < 5
            else "success"
        )

        devices.append(
            make_device(
                device_id,
                status=status
            )
        )

    # Onceki asamadan kalan cihazlar
    devices.append(
        make_device(
            "OTA-Client-01"
        )
    )

    devices.append(
        make_device(
            "Client-02",
            current_version=1,
            status="rejected"
        )
    )

    result = fleet_summary(
        devices,
        make_rollout(100)
    )

    assert result["total_devices"] == 10

    assert result["reported_devices"] == 10

    assert result["updated_devices"] == 10

    assert result["healthy_devices"] == 10

    assert result["rejected_devices"] == 0

    assert result["progress"] == 100

    print("Tum Canary cihazlari guncel.")


# ==================================================
# TEST 12: Hedef surumde fakat hata bildiren cihaz
# ==================================================

def test_target_version_with_failure():

    devices = [
        make_device(
            "Canary-01",
            current_version=3,
            status="failed"
        )
    ]

    result = fleet_summary(
        devices,
        make_rollout(10)
    )

    assert result["updated_devices"] == 1

    assert result["healthy_devices"] == 0

    assert result["failed_devices"] == 1

    print("Surum ve islem durumu ayri hesaplandi.")


# ==================================================
# TEST 13: Grafik hesaplamalari
# ==================================================

def test_chart_distributions():

    rows = [
        make_device(
            "Canary-01",
            status="success"
        ),
        make_device(
            "Canary-02",
            status="no_update"
        ),
        make_device(
            "Canary-03",
            current_version=1,
            status="rejected"
        )
    ]

    status_result = status_distribution(
        rows
    )

    version_result = version_distribution(
        rows
    )

    assert status_result == {
        "success": 1,
        "no_update": 1,
        "rejected": 1
    }

    assert version_result == {
        "v3": 2,
        "v1": 1
    }

    print("Grafik verileri dogru hesaplandi.")


# ==================================================
# TEST 14: Gecmis kayitlarinin filtrelenmesi
# ==================================================

def test_history_filter():

    history = [
        make_device(
            "Canary-01",
            status="success"
        ),
        make_device(
            "Canary-01",
            status="rejected"
        ),
        make_device(
            "Canary-02",
            status="success"
        ),
        make_device(
            "OTA-Client-01",
            status="success"
        )
    ]

    result = filter_history(
        history,
        device_id="Canary-01",
        status="success",
        canary_only=True
    )

    assert len(result) == 1

    assert result[0]["device_id"] == "Canary-01"

    assert result[0]["status"] == "success"

    canary_results = filter_history(
        history,
        canary_only=True
    )

    assert len(canary_results) == 3

    print("Gecmis filtreleme basarili.")