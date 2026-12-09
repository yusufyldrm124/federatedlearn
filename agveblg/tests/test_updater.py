import json
import sqlite3
import zipfile
import pytest

from pathlib import Path
from contextlib import closing
from functools import partial
from unittest.mock import MagicMock

from server.key_generator import (
    generate_keys,
    load_private_key
)

from server.metadata_generator import (
    create_metadata
)

from client.state_manager import (
    initialize_state,
    read_state,
    get_state_path
)

from client.version_checker import (
    RollbackError
)

from client.package_validator import (
    PackageValidationError
)

from client.updater import (
    install_package,
    run_active_model
)

from client import main


BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models"

DEVICE_ID = "Test-Client"


# Gecici test ortami olustur
@pytest.fixture
def environment(tmp_path):

    private_path, public_path = generate_keys(
        tmp_path / "keys"
    )

    state_root = tmp_path / "client_state"

    initialize_state(
        device_id=DEVICE_ID,
        state_root=state_root
    )

    return {
        "path": tmp_path,
        "private": private_path,
        "public": public_path,
        "state_root": state_root
    }


# Gecerli veya bozuk test paketi olustur
def create_test_package(
        env,
        version,
        valid=True):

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

    # Gecersiz imza senaryosu
    if not valid:

        signature = bytearray(signature)

        signature[0] ^= 1

        signature = bytes(signature)

    package_path = (
        env["path"]
        / f"model_update_v{version}.zip"
    )

    with zipfile.ZipFile(
            package_path,
            "w",
            compression=zipfile.ZIP_DEFLATED
    ) as package:

        package.writestr(
            "model.onnx",
            model_bytes
        )

        package.writestr(
            "metadata.json",
            metadata_bytes
        )

        package.writestr(
            "signature.sig",
            signature
        )

    return package_path


# Test paketini kur
def install_test_package(
        env,
        version,
        valid=True):

    path = create_test_package(
        env,
        version,
        valid
    )

    return install_package(
        package_path=path,
        device_id=DEVICE_ID,
        expected_version=version,
        state_root=env["state_root"],
        public_key_path=env["public"]
    )


# Test istemcisinin durumunu oku
def get_test_state(env):

    return read_state(
        DEVICE_ID,
        env["state_root"]
    )


# ==================================================
# TEST 1: Baslangic modeli
# ==================================================

def test_initial_state(environment):

    env = environment

    state = get_test_state(env)

    assert state.version == 1

    assert state.model_bytes == (
        MODEL_DIR / "global_v1.onnx"
    ).read_bytes()

    assert len(state.sha256) == 64

    print("Baslangic modeli basariyla olusturuldu.")


# ==================================================
# TEST 2: Gecerli model kurulumu ve calistirma
# ==================================================

def test_install_and_inference(environment):

    env = environment

    result = install_test_package(
        env,
        version=3
    )

    assert result.version == 3

    # Kalici surumu yeniden oku
    state = get_test_state(env)

    assert state.version == 3

    assert state.model_bytes == (
        MODEL_DIR / "global_v3.onnx"
    ).read_bytes()

    # Gercek aktif modeli calistir
    output = run_active_model(
        device_id=DEVICE_ID,
        input_value=10.0,
        state_root=env["state_root"]
    )

    assert output.tolist() == [30.0]

    print("v3 modeli kuruldu ve calistirildi.")


# ==================================================
# TEST 3: Istemci tekrar baslatilinca surum korunsun
# ==================================================

def test_initialize_does_not_reset(environment):

    env = environment

    install_test_package(
        env,
        version=3
    )

    # Istemciyi tekrar baslat
    state = initialize_state(
        device_id=DEVICE_ID,
        state_root=env["state_root"]
    )

    assert state.version == 3

    print("Kalici surum korunuyor.")


# ==================================================
# TEST 4-5: Eski veya ayni surum kurulmasin
# ==================================================

@pytest.mark.parametrize(
    "target_version",
    [1, 2]
)
def test_reject_old_or_equal(
        environment,
        target_version):

    env = environment

    # Once v2 modelini kur
    install_test_package(
        env,
        version=2
    )

    original_state = get_test_state(env)

    # v1 eski surum, v2 ayni surum
    with pytest.raises(RollbackError):

        install_test_package(
            env,
            version=target_version
        )

    final_state = get_test_state(env)

    assert final_state == original_state

    assert final_state.version == 2

    print(
        f"v{target_version} kurulumu engellendi."
    )


# ==================================================
# TEST 6: Gecersiz imzali paket reddedilsin
# ==================================================

def test_invalid_signature_preserves_state(
        environment):

    env = environment

    original_state = get_test_state(env)

    with pytest.raises(
            PackageValidationError,
            match="Dijital imza"):

        install_test_package(
            env,
            version=3,
            valid=False
        )

    final_state = get_test_state(env)

    assert final_state == original_state

    assert final_state.version == 1

    print(
        "Gecersiz imza reddedildi. "
        "Eski model korundu."
    )


# ==================================================
# TEST 7: Atomik kurulum hatasi
# ==================================================

def test_atomic_failure(environment):

    env = environment

    original_state = get_test_state(env)

    db_path = get_state_path(
        DEVICE_ID,
        env["state_root"]
    )

    # Guncelleme sirasinda veritabani hatasi uret
    with closing(
            sqlite3.connect(db_path)
    ) as connection:

        with connection:

            connection.execute("""
                CREATE TRIGGER simulated_failure
                AFTER UPDATE ON active_model
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Simulated update failure'
                    );
                END;
            """)

    # Kurulum basarisiz olmali
    with pytest.raises(sqlite3.DatabaseError):

        install_test_package(
            env,
            version=3
        )

    # Onceki model ve surum degismemeli
    final_state = get_test_state(env)

    assert final_state == original_state

    assert final_state.version == 1

    output = run_active_model(
        device_id=DEVICE_ID,
        input_value=10.0,
        state_root=env["state_root"]
    )

    assert output.tolist() == [10.0]

    print(
        "Atomik kurulum hatasi sonrasi "
        "eski model korundu."
    )


# ==================================================
# TEST 8: Baslatilmamis istemci
# ==================================================

def test_missing_state(tmp_path):

    with pytest.raises(FileNotFoundError):

        read_state(
            device_id="Unknown-Client",
            state_root=tmp_path
        )

    assert not list(tmp_path.glob("*.db"))

    print("Baslatilmamis istemci reddedildi.")


# ==================================================
# TEST 9: Yerel model verisinin bozulmasi
# ==================================================

def test_corrupted_local_state(environment):

    env = environment

    db_path = get_state_path(
        DEVICE_ID,
        env["state_root"]
    )

    # Sadece gecici test veritabanini boz
    with closing(
            sqlite3.connect(db_path)
    ) as connection:

        with connection:

            connection.execute("""
                UPDATE active_model
                SET model_data = ?
                WHERE id = 1
            """, (
                sqlite3.Binary(b"CORRUPTED_MODEL"),
            ))

    with pytest.raises(
            ValueError,
            match="butunlugu"):

        get_test_state(env)

    print("Yerel model bozulmasi tespit edildi.")


# ==================================================
# TEST 10-11: Istemci entegrasyonu
# ==================================================

@pytest.mark.parametrize(
    "valid",
    [True, False]
)
def test_client_install(
        environment,
        monkeypatch,
        valid):

    env = environment

    package_path = create_test_package(
        env,
        version=3,
        valid=valid
    )

    # Sunucu yanitini simule et
    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(return_value={
            "version": 3,
            "package_size": package_path.stat().st_size
        })
    )

    # Indirme islemini simule et
    monkeypatch.setattr(
        main,
        "download_package",
        MagicMock(return_value=package_path)
    )

    monkeypatch.setattr(
        main,
        "DOWNLOAD_DIR",
        env["path"] / "downloads"
    )

    # Gercek kurulum fonksiyonu kullanilsin
    # Ancak gecici test anahtariyla dogrulansin
    monkeypatch.setattr(
        main,
        "install_package",
        partial(
            install_package,
            public_key_path=env["public"]
        )
    )

    report_mock = MagicMock()

    monkeypatch.setattr(
        main,
        "report_result",
        report_mock
    )

    # Sahte current_version degeri dikkate alinmamali
    result = main.run_client(
        device_id=DEVICE_ID,
        current_version=99,
        install=True,
        state_root=env["state_root"]
    )

    expected_status = (
        "success" if valid else "rejected"
    )

    expected_version = (
        3 if valid else 1
    )

    assert result == expected_status

    state = get_test_state(env)

    assert state.version == expected_version

    report_mock.assert_called_once()

    report = report_mock.call_args.kwargs

    assert report["status"] == expected_status

    assert report["current_version"] == expected_version

    assert report["target_version"] == 3

    print(
        f"Istemci entegrasyon sonucu: "
        f"{expected_status}"
    )


# ==================================================
# TEST 12: Zaten guncel istemci
# ==================================================

def test_client_no_update(
        environment,
        monkeypatch):

    env = environment

    # Once v3 modelini kur
    install_test_package(
        env,
        version=3
    )

    monkeypatch.setattr(
        main,
        "get_latest_version",
        MagicMock(return_value={
            "version": 3,
            "package_size": 1000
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
        device_id=DEVICE_ID,
        install=True,
        state_root=env["state_root"]
    )

    assert result == "no_update"

    download_mock.assert_not_called()

    assert get_test_state(env).version == 3

    print("Guncel istemci tekrar paket indirmedi.")