import shutil
import pytest

from pathlib import Path
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from server.main import create_app

from client import fleet


BASE_DIR = Path(__file__).resolve().parent.parent

PACKAGE_DIR = BASE_DIR / "packages"


# Gecici test ortami
@pytest.fixture
def repository(tmp_path):

    package_dir = tmp_path / "packages"

    package_dir.mkdir()

    for version in [1, 2, 3]:

        filename = (
            f"model_update_v{version}.zip"
        )

        shutil.copyfile(
            PACKAGE_DIR / filename,
            package_dir / filename
        )

    db_path = tmp_path / "test_rollout.db"

    return package_dir, db_path


# Gecici FastAPI uygulamasi
@pytest.fixture
def api_client(repository):

    package_dir, db_path = repository

    app = create_app(
        package_dir=package_dir,
        db_path=db_path
    )

    with TestClient(app) as client:

        yield client


# Test icin dagitim oranini degistir
def change_stage(
        client,
        percentage,
        version=3):

    return client.post(
        "/rollout",
        json={
            "version": version,
            "percentage": percentage
        }
    )


# ==================================================
# TEST 1: Dagitim kapaliyken eski API calismali
# ==================================================

def test_inactive_rollout(api_client):

    response = api_client.get("/rollout")

    assert response.status_code == 200

    assert response.json()["active"] is False

    response = api_client.get("/latest")

    assert response.status_code == 200

    assert response.json()["version"] == 3


# ==================================================
# TEST 2: Ilk dagitim yuzde 10 ile baslamali
# ==================================================

def test_initial_stage(api_client):

    response = change_stage(
        api_client,
        30
    )

    assert response.status_code == 409

    response = change_stage(
        api_client,
        10
    )

    assert response.status_code == 200

    data = response.json()

    assert data["percentage"] == 10

    assert data["eligible_devices"] == [
        "Canary-01"
    ]


# ==================================================
# TEST 3: Dagitim sirayla genislemeli
# ==================================================

def test_sequential_rollout(api_client):

    for percentage in [10, 30, 50, 100]:

        response = change_stage(
            api_client,
            percentage
        )

        assert response.status_code == 200

        data = response.json()

        assert data["percentage"] == percentage

        assert len(
            data["eligible_devices"]
        ) == percentage // 10

    print("Butun dagitim asamalari basarili.")


# ==================================================
# TEST 4: Secilmeyen cihaz reddedilmeli
# ==================================================

def test_ineligible_device(api_client):

    assert change_stage(
        api_client,
        10
    ).status_code == 200

    response = api_client.get(
        "/rollout/Canary-02/latest"
    )

    assert response.status_code == 403

    response = api_client.get(
        "/rollout/Canary-02/download/3"
    )

    assert response.status_code == 403

    print("Secilmeyen cihaz reddedildi.")


# ==================================================
# TEST 5: Secilen cihaz paket indirebilmeli
# ==================================================

def test_eligible_device(api_client):

    assert change_stage(
        api_client,
        10
    ).status_code == 200

    response = api_client.get(
        "/rollout/Canary-01/latest"
    )

    assert response.status_code == 200

    assert response.json()["version"] == 3

    response = api_client.get(
        "/rollout/Canary-01/download/3"
    )

    assert response.status_code == 200

    original_package = (
        PACKAGE_DIR / "model_update_v3.zip"
    )

    assert response.content == (
        original_package.read_bytes()
    )

    print("Secilen cihaz paketi indirebildi.")


# ==================================================
# TEST 6: Eski API ile dagitim atlanamamali
# ==================================================

def test_legacy_download_blocked(api_client):

    assert change_stage(
        api_client,
        10
    ).status_code == 200

    response = api_client.get("/latest")

    assert response.status_code == 403

    response = api_client.get("/download/3")

    assert response.status_code == 403

    print("Eski indirme yolu engellendi.")


# ==================================================
# TEST 7: Dagitim asamasi atlanamamali
# ==================================================

def test_skip_stage(api_client):

    assert change_stage(
        api_client,
        10
    ).status_code == 200

    response = change_stage(
        api_client,
        100
    )

    assert response.status_code == 409

    state = api_client.get(
        "/rollout"
    ).json()

    assert state["percentage"] == 10


# ==================================================
# TEST 8: Dagitim orani geriye alinamamali
# ==================================================

def test_decrease_stage(api_client):

    for percentage in [10, 30]:

        assert change_stage(
            api_client,
            percentage
        ).status_code == 200

    response = change_stage(
        api_client,
        10
    )

    assert response.status_code == 409

    state = api_client.get(
        "/rollout"
    ).json()

    assert state["percentage"] == 30


# ==================================================
# TEST 9: Aktif dagitim tamamlanmadan hedef degismesin
# ==================================================

def test_change_target_during_rollout(api_client):

    assert change_stage(
        api_client,
        10,
        version=2
    ).status_code == 200

    response = change_stage(
        api_client,
        10,
        version=3
    )

    assert response.status_code == 409

    state = api_client.get(
        "/rollout"
    ).json()

    assert state["version"] == 2


# ==================================================
# TEST 10: Yanlis surumun indirilmesi engellensin
# ==================================================

def test_wrong_package_version(api_client):

    assert change_stage(
        api_client,
        10
    ).status_code == 200

    response = api_client.get(
        "/rollout/Canary-01/download/1"
    )

    assert response.status_code == 403

    print("Yanlis surumun indirilmesi engellendi.")


# ==================================================
# TEST 11: Dagitim durumu kalici olmali
# ==================================================

def test_rollout_persistence(repository):

    package_dir, db_path = repository

    app = create_app(
        package_dir=package_dir,
        db_path=db_path
    )

    with TestClient(app) as client:

        assert change_stage(
            client,
            10
        ).status_code == 200

        assert change_stage(
            client,
            30
        ).status_code == 200

    # Sunucuyu yeniden olustur
    restarted_app = create_app(
        package_dir=package_dir,
        db_path=db_path
    )

    with TestClient(restarted_app) as client:

        response = client.get("/rollout")

        assert response.status_code == 200

        assert response.json()["percentage"] == 30

        assert len(
            response.json()["eligible_devices"]
        ) == 3

    print("Dagitim durumu kalici olarak korundu.")


# ==================================================
# TEST 12: Bir hata olursa dagitim durdurulmali
# ==================================================

def test_rollout_stops_on_failure(monkeypatch):

    monkeypatch.setattr(
        fleet,
        "prepare_devices",
        MagicMock()
    )

    monkeypatch.setattr(
        fleet,
        "get_rollout",
        MagicMock(return_value={
            "active": False,
            "version": None,
            "percentage": 0
        })
    )

    stage_mock = MagicMock()

    monkeypatch.setattr(
        fleet,
        "set_rollout",
        stage_mock
    )

    # Ilk istemcinin basarisiz oldugunu simule et
    update_mock = MagicMock(
        return_value=False
    )

    monkeypatch.setattr(
        fleet,
        "update_device",
        update_mock
    )

    result = fleet.run_rollout(
        target_version=3
    )

    assert result is False

    # Sadece yuzde 10 asamasi etkinlesmeli
    stage_mock.assert_called_once_with(
        3, 10
    )

    update_mock.assert_called_once_with(
        "Canary-01", 3
    )

    print("Hatali dagitim basariyla durduruldu.")


# ==================================================
# TEST 13: Basarili dagitim yuzde 100'e ulasmali
# ==================================================

def test_complete_rollout(monkeypatch):

    monkeypatch.setattr(
        fleet,
        "prepare_devices",
        MagicMock()
    )

    monkeypatch.setattr(
        fleet,
        "get_rollout",
        MagicMock(return_value={
            "active": False,
            "version": None,
            "percentage": 0
        })
    )

    stage_mock = MagicMock()

    monkeypatch.setattr(
        fleet,
        "set_rollout",
        stage_mock
    )

    update_mock = MagicMock(
        return_value=True
    )

    monkeypatch.setattr(
        fleet,
        "update_device",
        update_mock
    )

    monkeypatch.setattr(
        fleet,
        "read_state",
        MagicMock(
            return_value=MagicMock(version=3)
        )
    )

    result = fleet.run_rollout(
        target_version=3
    )

    assert result is True

    called_stages = [
        item.args[1]
        for item in stage_mock.call_args_list
    ]

    assert called_stages == [
        10, 30, 50, 100
    ]

    # Her asamada izin verilen cihazlar kontrol edilir
    assert update_mock.call_count == 19

    updated_devices = {
        item.args[0]
        for item in update_mock.call_args_list
    }

    assert len(updated_devices) == 10

    print("Kademeli dagitim yuzde 100'e ulasti.")