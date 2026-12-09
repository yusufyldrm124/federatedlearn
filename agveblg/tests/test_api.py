import pytest
import shutil

from pathlib import Path
from fastapi.testclient import TestClient

from server.main import create_app


BASE_DIR = Path(__file__).resolve().parent.parent

PACKAGE_DIR = BASE_DIR / "packages"


# Gecici API test ortami
@pytest.fixture
def api_client(tmp_path):

    test_package_dir = tmp_path / "packages"
    test_package_dir.mkdir()

    # Gercek paketlerin kopyalarini olustur
    for version in [1, 2, 3]:

        package_name = f"model_update_v{version}.zip"

        shutil.copyfile(
            PACKAGE_DIR / package_name,
            test_package_dir / package_name
        )

    # Gecici veritabani
    test_db = tmp_path / "test_ota.db"

    app = create_app(
        package_dir=test_package_dir,
        db_path=test_db
    )

    with TestClient(app) as client:

        yield client


# TEST 1: Sunucu durum kontrolu
def test_home(api_client):

    response = api_client.get("/")

    assert response.status_code == 200

    assert response.json()["status"] == "online"


# TEST 2: Mevcut surumleri listele
def test_versions(api_client):

    response = api_client.get("/versions")

    assert response.status_code == 200

    assert response.json()["versions"] == [1, 2, 3]


# TEST 3: En guncel surum kontrolu
def test_latest(api_client):

    response = api_client.get("/latest")

    assert response.status_code == 200

    data = response.json()

    assert data["version"] == 3

    assert data["download_url"] == "/download/3"


# TEST 4: Paket indirme kontrolu
@pytest.mark.parametrize("version", [1, 2, 3])
def test_download(api_client, version):

    response = api_client.get(
        f"/download/{version}"
    )

    assert response.status_code == 200

    assert response.headers[
        "content-type"
    ].startswith("application/zip")

    original_package = (
        PACKAGE_DIR / f"model_update_v{version}.zip"
    )

    assert response.content == (
        original_package.read_bytes()
    )


# TEST 5: Olmayan paketi indirme
def test_missing_package(api_client):

    response = api_client.get("/download/99")

    assert response.status_code == 404


# TEST 6: Gecersiz surum numarasi
def test_invalid_version(api_client):

    response = api_client.get("/download/0")

    assert response.status_code == 400


# TEST 7: Guncelleme raporu gonderme
def test_report(api_client):

    report = {
        "device_id": "Test-Client-01",
        "current_version": 2,
        "target_version": 2,
        "status": "success",
        "message": "Test basarili."
    }

    response = api_client.post(
        "/report",
        json=report
    )

    assert response.status_code == 200

    assert response.json()["success"] is True


# TEST 8: Cihaz durumlarini listeleme
def test_devices(api_client):

    report = {
        "device_id": "Test-Client-01",
        "current_version": 2,
        "target_version": 2,
        "status": "success",
        "message": "Test."
    }

    api_client.post("/report", json=report)

    # Ayni cihaz daha yeni bir rapor gondersin
    report["current_version"] = 3
    report["target_version"] = 3

    api_client.post("/report", json=report)

    response = api_client.get("/devices")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1

    assert data["devices"][0]["current_version"] == 3


# TEST 9: Guncelleme gecmisini listeleme
def test_history(api_client):

    report = {
        "device_id": "Test-Client-01",
        "current_version": 1,
        "target_version": 2,
        "status": "rejected",
        "message": "Imza hatasi."
    }

    api_client.post("/report", json=report)

    response = api_client.get("/history")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1

    assert data["history"][0]["status"] == "rejected"


# TEST 10: Gecersiz rapor verisi
def test_invalid_report(api_client):

    report = {
        "device_id": "Test-Client-01",
        "current_version": -1,
        "target_version": 2,
        "status": "unknown"
    }

    response = api_client.post(
        "/report",
        json=report
    )

    assert response.status_code == 422


# TEST 11: Paket bulunmayan sunucu
def test_empty_repository(tmp_path):

    app = create_app(
        package_dir=tmp_path / "empty_packages",
        db_path=tmp_path / "empty.db"
    )

    with TestClient(app) as client:

        response = client.get("/latest")

        assert response.status_code == 404