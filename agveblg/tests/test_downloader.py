import pytest
import requests

from unittest.mock import MagicMock

from client import downloader
from client import main


# Sahte HTTP yaniti olustur
def fake_response(
        data=None,
        chunks=None,
        status_code=200):

    response = MagicMock()

    response.status_code = status_code

    response.json.return_value = data

    response.headers = {
        "Content-Type": "application/zip"
    }

    response.iter_content.return_value = (
        chunks if chunks is not None else []
    )

    response.__enter__.return_value = response

    return response


# TEST 1: En guncel surum
def test_latest_version(monkeypatch):

    response = fake_response(
        data={
            "version": 3,
            "package_size": 100
        }
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    result = downloader.get_latest_version()

    assert result["version"] == 3
    assert result["package_size"] == 100


# TEST 2: Gecersiz sunucu bilgileri
@pytest.mark.parametrize("data", [
    {"version": 0, "package_size": 100},
    {"version": 3, "package_size": -1},
    {
        "version": 3,
        "package_size": downloader.MAX_PACKAGE_SIZE + 1
    }
])
def test_invalid_latest(monkeypatch, data):

    response = fake_response(data=data)

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    with pytest.raises(ValueError):
        downloader.get_latest_version()


# TEST 3: Basarili paket indirme
def test_download_success(monkeypatch, tmp_path):

    response = fake_response(
        chunks=[b"abc", b"def"]
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    package_path = downloader.download_package(
        version=3,
        expected_size=6,
        download_dir=tmp_path
    )

    assert package_path.is_file()
    assert package_path.read_bytes() == b"abcdef"
    assert not list(tmp_path.glob("*.part"))


# TEST 4: Eksik paket
def test_incomplete_download(monkeypatch, tmp_path):

    response = fake_response(
        chunks=[b"abc"]
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    with pytest.raises(ValueError, match="eksik"):

        downloader.download_package(
            version=3,
            expected_size=10,
            download_dir=tmp_path
        )

    assert not list(tmp_path.glob("*.zip"))
    assert not list(tmp_path.glob("*.part"))


# TEST 5: Beklenenden buyuk paket
def test_oversized_download(monkeypatch, tmp_path):

    response = fake_response(
        chunks=[b"abcdefghij"]
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    with pytest.raises(ValueError, match="boyut"):

        downloader.download_package(
            version=3,
            expected_size=5,
            download_dir=tmp_path
        )

    assert not list(tmp_path.glob("*.zip"))
    assert not list(tmp_path.glob("*.part"))


# TEST 6: Indirme sirasinda ag kesintisi
def test_network_interruption(monkeypatch, tmp_path):

    def broken_stream():

        yield b"abc"

        raise requests.ConnectionError(
            "Baglanti kesildi."
        )

    response = fake_response(
        chunks=broken_stream()
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    # Onceden indirilmis dosya
    existing_package = (
        tmp_path / "model_update_v3.zip"
    )

    existing_package.write_bytes(b"OLD_PACKAGE")

    with pytest.raises(requests.ConnectionError):

        downloader.download_package(
            version=3,
            expected_size=10,
            download_dir=tmp_path
        )

    # Eski paket zarar gormemeli
    assert existing_package.read_bytes() == b"OLD_PACKAGE"

    assert not list(tmp_path.glob("*.part"))


# TEST 7: HTTP hatasi
def test_http_error(monkeypatch, tmp_path):

    response = fake_response(status_code=404)

    response.raise_for_status.side_effect = (
        requests.HTTPError("404 Not Found")
    )

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    with pytest.raises(requests.HTTPError):

        downloader.download_package(
            version=99,
            expected_size=100,
            download_dir=tmp_path
        )

    assert not list(tmp_path.glob("*.zip"))


# TEST 8: HTTP yonlendirmesi
def test_redirect(monkeypatch):

    response = fake_response(status_code=302)

    monkeypatch.setattr(
        downloader.requests,
        "get",
        MagicMock(return_value=response)
    )

    with pytest.raises(ValueError):

        downloader.get_latest_version()


# TEST 9: Rapor gonderme
def test_report_result(monkeypatch):

    response = fake_response(
        data={"success": True, "log_id": 1}
    )

    post_mock = MagicMock(
        return_value=response
    )

    monkeypatch.setattr(
        downloader.requests,
        "post",
        post_mock
    )

    result = downloader.report_result(
        device_id="Test-Client",
        current_version=1,
        target_version=3,
        status="downloaded",
        message="Paket indirildi."
    )

    assert result["success"] is True

    sent_report = post_mock.call_args.kwargs["json"]

    assert sent_report["device_id"] == "Test-Client"
    assert sent_report["current_version"] == 1
    assert sent_report["target_version"] == 3
    assert sent_report["status"] == "downloaded"


# TEST 10-11: Guncel ve eski surum bildirimi
@pytest.mark.parametrize(
    "current_version, expected_status",
    [
        (3, "no_update"),
        (4, "rejected")
    ]
)
def test_no_download(
        monkeypatch,
        current_version,
        expected_status):

    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(return_value={
            "version": 3,
            "package_size": 100
        })
    )

    download_mock = MagicMock()

    monkeypatch.setattr(
        main,
        "download_package",
        download_mock
    )

    monkeypatch.setattr(
        main,
        "report_result",
        MagicMock()
    )

    result = main.run_client(
        device_id="Test-Client",
        current_version=current_version
    )

    assert result == expected_status

    download_mock.assert_not_called()


# TEST 12: Yeni guncelleme bulundu
def test_client_download(monkeypatch, tmp_path):

    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(return_value={
            "version": 3,
            "package_size": 100
        })
    )

    download_mock = MagicMock(
        return_value=tmp_path / "model_update_v3.zip"
    )

    report_mock = MagicMock()

    monkeypatch.setattr(
        main,
        "download_package",
        download_mock
    )

    monkeypatch.setattr(
        main,
        "report_result",
        report_mock
    )

    monkeypatch.setattr(
        main,
        "DOWNLOAD_DIR",
        tmp_path
    )

    result = main.run_client(
        device_id="Test-Client",
        current_version=1
    )

    assert result == "downloaded"

    download_mock.assert_called_once()

    report = report_mock.call_args.kwargs

    # Indirme basarili olsa bile aktif surum degismemeli
    assert report["current_version"] == 1
    assert report["target_version"] == 3
    assert report["status"] == "downloaded"


# TEST 13: Sunucuya baglanilamiyor
def test_client_connection_error(monkeypatch):

    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(
            side_effect=requests.ConnectionError(
                "Sunucu kapali."
            )
        )
    )

    report_mock = MagicMock()

    monkeypatch.setattr(
        main,
        "report_result",
        report_mock
    )

    result = main.run_client()

    assert result == "failed"

    assert (
        report_mock.call_args.kwargs["status"]
        == "failed"
    )