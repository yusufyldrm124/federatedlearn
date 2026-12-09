import json
import hashlib
import zipfile
import pytest

from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

from server.key_generator import (
    generate_keys,
    load_private_key
)

from server.metadata_generator import create_metadata

from client.package_validator import (
    validate_package,
    PackageValidationError,
    MAX_METADATA_SIZE
)

from client import main


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"


# Gecici test ortami ve anahtarlari olustur
@pytest.fixture
def environment(tmp_path):

    private_path, public_path = generate_keys(
        tmp_path / "keys"
    )

    return {
        "path": tmp_path,
        "private": private_path,
        "public": public_path
    }


# Test icin paket dosyalarini hazirla
def prepare_files(env, version=2):

    model_bytes = (
        MODEL_DIR / f"global_v{version}.onnx"
    ).read_bytes()

    metadata = create_metadata(
        version=version,
        federated_round=version * 5,
        public_key_path=env["public"]
    )

    metadata_bytes = json.dumps(
        metadata
    ).encode("utf-8")

    private_key = load_private_key(
        env["private"]
    )

    signature = private_key.sign(
        metadata_bytes
    )

    return {
        "model.onnx": model_bytes,
        "metadata.json": metadata_bytes,
        "signature.sig": signature
    }


# Metadata dosyasini yeniden imzala
def resign_metadata(env, files, metadata):

    metadata_bytes = json.dumps(
        metadata
    ).encode("utf-8")

    private_key = load_private_key(
        env["private"]
    )

    files["metadata.json"] = metadata_bytes

    files["signature.sig"] = private_key.sign(
        metadata_bytes
    )


# Test ZIP dosyasini olustur
def write_package(env, files):

    package_path = env["path"] / "test_update.zip"

    with zipfile.ZipFile(
            package_path,
            "w",
            compression=zipfile.ZIP_DEFLATED
    ) as package:

        entries = (
            files.items()
            if isinstance(files, dict)
            else files
        )

        for name, data in entries:

            package.writestr(name, data)

    return package_path


# Test paketini dogrula
def verify_package(env, path, version=2):

    return validate_package(
        package_path=path,
        expected_version=version,
        public_key_path=env["public"],
        device_platform="windows"
    )


# ==================================================
# TEST 1-3: Gecerli OTA paketlerinin dogrulanmasi
# ==================================================

@pytest.mark.parametrize("version", [1, 2, 3])
def test_valid_package(environment, version):

    env = environment

    files = prepare_files(env, version)

    path = write_package(env, files)

    result = verify_package(
        env,
        path,
        version
    )

    assert result.metadata["version"] == version

    assert result.model_bytes == files["model.onnx"]

    print(f"v{version} paketi basariyla dogrulandi.")


# ==================================================
# TEST 4-6: Degistirilmis dosyalarin reddedilmesi
# ==================================================

@pytest.mark.parametrize("filename", [
    "model.onnx",
    "metadata.json",
    "signature.sig"
])
def test_tampered_file(environment, filename):

    env = environment

    files = prepare_files(env)

    # Dosyanin ilk byte'indaki bir biti degistir
    data = bytearray(files[filename])

    data[0] ^= 1

    files[filename] = bytes(data)

    path = write_package(env, files)

    with pytest.raises(PackageValidationError):

        verify_package(env, path)

    print(f"Degistirilmis {filename} reddedildi.")


# ==================================================
# TEST 7: Yanlis acik anahtar
# ==================================================

def test_wrong_public_key(environment):

    env = environment

    files = prepare_files(env)

    path = write_package(env, files)

    _, wrong_public = generate_keys(
        env["path"] / "wrong_keys"
    )

    with pytest.raises(
            PackageValidationError,
            match="Dijital imza"):

        validate_package(
            package_path=path,
            expected_version=2,
            public_key_path=wrong_public,
            device_platform="windows"
        )

    print("Yanlis acik anahtar reddedildi.")


# ==================================================
# TEST 8-11: Gecersiz metadata senaryolari
# ==================================================

@pytest.mark.parametrize("scenario", [
    "expired",
    "future",
    "incompatible",
    "wrong_size"
])
def test_invalid_metadata(environment, scenario):

    env = environment

    files = prepare_files(env)

    metadata = json.loads(
        files["metadata.json"]
    )

    now = datetime.now(timezone.utc)

    # Suresi dolmus paket
    if scenario == "expired":

        metadata["created_at"] = (
            now - timedelta(days=40)
        ).isoformat()

        metadata["expires_at"] = (
            now - timedelta(days=10)
        ).isoformat()

    # Gelecekte olusturulmus paket
    elif scenario == "future":

        metadata["created_at"] = (
            now + timedelta(days=1)
        ).isoformat()

        metadata["expires_at"] = (
            now + timedelta(days=31)
        ).isoformat()

    # Uyumsuz cihaz
    elif scenario == "incompatible":

        metadata["compatible_devices"] = [
            "android"
        ]

    # Yanlis model dosya boyutu
    elif scenario == "wrong_size":

        metadata["file_size"] += 10

    # Hatali metadatayi gecerli test anahtariyla imzala
    resign_metadata(
        env,
        files,
        metadata
    )

    path = write_package(env, files)

    with pytest.raises(PackageValidationError):

        verify_package(env, path)

    print(f"{scenario} senaryosu reddedildi.")


# ==================================================
# TEST 12: Yanlis surum numarasi
# ==================================================

def test_wrong_version(environment):

    env = environment

    files = prepare_files(
        env,
        version=2
    )

    path = write_package(env, files)

    with pytest.raises(
            PackageValidationError,
            match="surumu"):

        verify_package(
            env,
            path,
            version=3
        )

    print("Yanlis model surumu reddedildi.")


# ==================================================
# TEST 13-15: Gecersiz ZIP icerikleri
# ==================================================

@pytest.mark.parametrize("scenario", [
    "extra",
    "missing",
    "duplicate"
])
def test_invalid_zip_content(environment, scenario):

    env = environment

    files = prepare_files(env)

    # Fazladan dosya
    if scenario == "extra":

        files["unexpected.txt"] = b"extra"

        path = write_package(env, files)

    # Eksik dosya
    elif scenario == "missing":

        del files["signature.sig"]

        path = write_package(env, files)

    # Tekrarlanan dosya adi
    elif scenario == "duplicate":

        entries = list(files.items())

        entries.append((
            "metadata.json",
            files["metadata.json"]
        ))

        with pytest.warns(
                UserWarning,
                match="Duplicate name"):

            path = write_package(env, entries)

    with pytest.raises(
            PackageValidationError,
            match="ZIP icerigi"):

        verify_package(env, path)

    print(f"{scenario} ZIP senaryosu reddedildi.")


# ==================================================
# TEST 16: Bozuk ZIP dosyasi
# ==================================================

def test_corrupted_zip(environment):

    env = environment

    path = env["path"] / "corrupted.zip"

    path.write_bytes(
        b"THIS_IS_NOT_A_ZIP"
    )

    with pytest.raises(PackageValidationError):

        verify_package(env, path)

    print("Bozuk ZIP paketi reddedildi.")


# ==================================================
# TEST 17: Gecerli imzali fakat bozuk ONNX dosyasi
# ==================================================

def test_invalid_onnx(environment):

    env = environment

    files = prepare_files(env)

    invalid_model = b"INVALID_ONNX_MODEL"

    files["model.onnx"] = invalid_model

    metadata = json.loads(
        files["metadata.json"]
    )

    # Yeni hash degerini olustur
    metadata["sha256"] = hashlib.sha256(
        invalid_model
    ).hexdigest()

    # Dosya boyutunu guncelle
    metadata["file_size"] = len(
        invalid_model
    )

    # Hash ve imza gecerli fakat ONNX dosyasi bozuk
    resign_metadata(
        env,
        files,
        metadata
    )

    path = write_package(env, files)

    with pytest.raises(
            PackageValidationError,
            match="ONNX dogrulama"):

        verify_package(env, path)

    print("Calismayan ONNX dosyasi reddedildi.")


# ==================================================
# TEST 18: Boyut sinirini asan metadata
# ==================================================

def test_oversized_metadata(environment):

    env = environment

    files = prepare_files(env)

    files["metadata.json"] = (
        b"A" * (MAX_METADATA_SIZE + 1)
    )

    path = write_package(env, files)

    with pytest.raises(
            PackageValidationError,
            match="boyut siniri"):

        verify_package(env, path)

    print("Buyuk metadata dosyasi reddedildi.")


# ==================================================
# TEST 19-20: Istemci entegrasyon testleri
# ==================================================

@pytest.mark.parametrize("valid", [True, False])
def test_client_verification(
        monkeypatch,
        tmp_path,
        valid):

    # Sunucudaki en yeni surumu simule et
    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(return_value={
            "version": 3,
            "package_size": 1000
        })
    )

    # Paket indirme islemini simule et
    monkeypatch.setattr(
        main,
        "download_package",
        MagicMock(
            return_value=(
                tmp_path / "model_update_v3.zip"
            )
        )
    )

    # Basarili guvenlik dogrulamasi
    if valid:

        validator = MagicMock(
            return_value=MagicMock(
                metadata={"version": 3}
            )
        )

    # Basarisiz guvenlik dogrulamasi
    else:

        validator = MagicMock(
            side_effect=PackageValidationError(
                "Dijital imza gecersiz."
            )
        )

    monkeypatch.setattr(
        main,
        "validate_package",
        validator
    )

    # Rapor gonderme islemini simule et
    report_mock = MagicMock()

    monkeypatch.setattr(
        main,
        "report_result",
        report_mock
    )

    # Istemciyi guvenlik kontrolu ile calistir
    result = main.run_client(
        device_id="Test-Client",
        current_version=1,
        verify=True
    )

    # Beklenen islem durumu
    expected_status = (
        "downloaded" if valid else "rejected"
    )

    assert result == expected_status

    # Dogrulama fonksiyonu bir kere calismali
    validator.assert_called_once()

    # Sunucuya gonderilen raporu kontrol et
    report_mock.assert_called_once()

    report = report_mock.call_args.kwargs

    assert report["status"] == expected_status

    assert report["device_id"] == "Test-Client"

    assert report["target_version"] == 3

    # Henuz model kurulumu yapilmamali
    assert report["current_version"] == 1

    print(
        f"Istemci entegrasyon testi basarili: "
        f"{expected_status}"
    )