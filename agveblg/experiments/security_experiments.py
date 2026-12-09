import csv
import json
import sqlite3
import zipfile
import tempfile

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient

from server.main import create_app

from server.key_generator import (
    generate_keys,
    load_private_key
)

from server.metadata_generator import create_metadata

from client.package_validator import (
    PackageValidationError,
    MAX_METADATA_SIZE
)

from client.version_checker import RollbackError

from client.state_manager import (
    initialize_state,
    read_state,
    get_state_path
)

from client.updater import (
    install_package,
    run_active_model
)


BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_DIR = BASE_DIR / "models"

RESULTS_DIR = BASE_DIR / "results"

DEVICE_ID = "Security-Test-01"


# ==========================================
# DENEY SENARYOLARI
# ==========================================

SCENARIOS = {
    "normal_update": "accepted",
    "model_manipulation": "rejected",
    "metadata_tampering": "rejected",
    "signature_forgery": "rejected",
    "rollback_attack": "rejected",
    "expired_package": "rejected",
    "wrong_public_key": "rejected",
    "zip_slip": "rejected",
    "zip_bomb": "rejected",
    "interrupted_update": "failed",
    "unauthorized_rollout": "blocked"
}


# Beklenen hata tipi ve hata mesaji
EXPECTED_ERRORS = {
    "model_manipulation": (
        PackageValidationError,
        "SHA-256"
    ),
    "metadata_tampering": (
        PackageValidationError,
        "Dijital imza"
    ),
    "signature_forgery": (
        PackageValidationError,
        "Dijital imza"
    ),
    "rollback_attack": (
        RollbackError,
        "Anti-Rollback"
    ),
    "expired_package": (
        PackageValidationError,
        "gecerlilik suresi dolmus"
    ),
    "wrong_public_key": (
        PackageValidationError,
        "Dijital imza"
    ),
    "zip_slip": (
        PackageValidationError,
        "ZIP icerigi"
    ),
    "zip_bomb": (
        PackageValidationError,
        "boyut siniri"
    ),
    "interrupted_update": (
        sqlite3.DatabaseError,
        "Simulated update failure"
    )
}


# ==========================================
# GECICI DENEY ORTAMI
# ==========================================

def prepare_environment(root):

    root = Path(root)

    private_path, public_path = generate_keys(
        root / "keys"
    )

    state_root = root / "client_state"

    package_dir = root / "packages"

    package_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    initialize_state(
        device_id=DEVICE_ID,
        state_root=state_root
    )

    return {
        "root": root,
        "private": private_path,
        "public": public_path,
        "state_root": state_root,
        "package_dir": package_dir
    }


# ==========================================
# DENEY PAKETINI OLUSTUR
# ==========================================

def create_experiment_package(
        env,
        version=3,
        scenario="normal_update"):

    model_bytes = (
        MODEL_DIR / f"global_v{version}.onnx"
    ).read_bytes()

    metadata = create_metadata(
        version=version,
        federated_round=version * 5,
        model_dir=MODEL_DIR,
        public_key_path=env["public"]
    )

    # Suresi dolmus fakat gecerli imzali paket
    if scenario == "expired_package":

        now = datetime.now(timezone.utc)

        metadata["created_at"] = (
            now - timedelta(days=40)
        ).isoformat()

        metadata["expires_at"] = (
            now - timedelta(days=10)
        ).isoformat()

    metadata_bytes = json.dumps(
        metadata
    ).encode("utf-8")

    private_key = load_private_key(
        env["private"]
    )

    signature = private_key.sign(
        metadata_bytes
    )

    files = {
        "model.onnx": model_bytes,
        "metadata.json": metadata_bytes,
        "signature.sig": signature
    }

    # ======================================
    # SENARYO: MODEL MANIPULATION
    # ======================================

    if scenario == "model_manipulation":

        modified_model = bytearray(
            model_bytes
        )

        # Model boyutunu degistirmeden veriyi boz
        modified_model[-1] ^= 1

        files["model.onnx"] = bytes(
            modified_model
        )

    # ======================================
    # SENARYO: METADATA TAMPERING
    # ======================================

    elif scenario == "metadata_tampering":

        # Imzalamadan sonra metadata degistirilir
        metadata["federated_round"] += 1

        files["metadata.json"] = json.dumps(
            metadata
        ).encode("utf-8")

    # ======================================
    # SENARYO: INVALID SIGNATURE
    # ======================================

    elif scenario == "signature_forgery":

        modified_signature = bytearray(
            signature
        )

        modified_signature[0] ^= 1

        files["signature.sig"] = bytes(
            modified_signature
        )

    # ======================================
    # SENARYO: ZIP SLIP
    # ======================================

    elif scenario == "zip_slip":

        # Yalnizca gecici ZIP icinde test girdisi
        files["../ota_test.txt"] = (
            b"PATH_TRAVERSAL_TEST"
        )

    # ======================================
    # SENARYO: ZIP BOMB SIMULASYONU
    # ======================================

    elif scenario == "zip_bomb":

        # Gercek zararli ZIP bombasi olusturmuyoruz.
        # Metadata boyut sinirini 1 byte asiyoruz.
        files["metadata.json"] = (
            b"A" * (MAX_METADATA_SIZE + 1)
        )

    # ZIP paketini olustur
    package_path = (
        env["package_dir"]
        / f"model_update_v{version}.zip"
    )

    with zipfile.ZipFile(
            package_path,
            "w",
            compression=zipfile.ZIP_DEFLATED
    ) as package:

        for name, content in files.items():

            package.writestr(
                name,
                content
            )

    return package_path


# ==========================================
# MODELI KUR
# ==========================================

def install_test_package(
        env,
        package_path,
        version,
        public_key_path=None):

    if public_key_path is None:

        public_key_path = env["public"]

    return install_package(
        package_path=package_path,
        device_id=DEVICE_ID,
        expected_version=version,
        state_root=env["state_root"],
        public_key_path=public_key_path
    )


# ==========================================
# AKTIF DURUMU OKU
# ==========================================

def get_state(env):

    return read_state(
        DEVICE_ID,
        env["state_root"]
    )


# ==========================================
# ATOMIK GUNCELLEME HATASI OLUSTUR
# ==========================================

def simulate_database_failure(env):

    db_path = get_state_path(
        DEVICE_ID,
        env["state_root"]
    )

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


# ==========================================
# YETKISIZ DAGITIM DENEYI
# ==========================================

def test_rollout_access(env, package_path):

    app = create_app(
        package_dir=env["package_dir"],
        db_path=env["root"] / "test_server.db"
    )

    with TestClient(app) as api:

        # Dagitim yalnizca yuzde 10
        response = api.post(
            "/rollout",
            json={
                "version": 3,
                "percentage": 10
            }
        )

        if response.status_code != 200:
            raise RuntimeError(
                "Test dagitimi baslatilamadi."
            )

        # Izin verilen cihaz
        allowed = api.get(
            "/rollout/Canary-01/download/3"
        )

        # Dagitima dahil olmayan cihaz
        denied = api.get(
            "/rollout/Canary-02/download/3"
        )

        # Eski API adresi
        legacy = api.get(
            "/download/3"
        )

        passed = (
            allowed.status_code == 200
            and allowed.content
            == package_path.read_bytes()
            and denied.status_code == 403
            and legacy.status_code == 403
        )

        detail = (
            f"Allowed={allowed.status_code}; "
            f"Denied={denied.status_code}; "
            f"Legacy={legacy.status_code}"
        )

        return passed, detail


# ==========================================
# TEK BIR DENEYI CALISTIR
# ==========================================

def run_experiment(scenario):

    if scenario not in SCENARIOS:

        raise ValueError(
            "Gecersiz deney senaryosu."
        )

    expected = SCENARIOS[scenario]

    result = {
        "scenario": scenario,
        "expected": expected,
        "observed": "error",
        "before_version": None,
        "after_version": None,
        "model_preserved": None,
        "active_model_output": None,
        "passed": False,
        "detail": ""
    }

    print("\n" + "=" * 65)
    print(f"DENEY: {scenario}")
    print("=" * 65)

    try:

        # Her deney icin bagimsiz gecici klasor
        with tempfile.TemporaryDirectory(
                prefix="ota_security_"
        ) as temp_dir:

            env = prepare_environment(
                temp_dir
            )

            target_version = 3

            public_key_path = env["public"]

            # Rollback deneyinde once v3 kurulur
            if scenario == "rollback_attack":

                initial_package = (
                    create_experiment_package(
                        env,
                        version=3
                    )
                )

                install_test_package(
                    env,
                    initial_package,
                    version=3
                )

                # Daha sonra eski v2 denenir
                target_version = 2

            before_state = get_state(env)

            result["before_version"] = (
                before_state.version
            )

            # Test paketini olustur
            package_path = (
                create_experiment_package(
                    env,
                    version=target_version,
                    scenario=scenario
                )
            )

            # Yanlis acik anahtar deneyi
            if scenario == "wrong_public_key":

                _, public_key_path = generate_keys(
                    env["root"] / "wrong_keys"
                )

            # Veritabani hatasi deneyi
            if scenario == "interrupted_update":

                simulate_database_failure(
                    env
                )

            matched_expected_error = False

            # Dagitim politikasi deneyi
            if scenario == "unauthorized_rollout":

                blocked, detail = (
                    test_rollout_access(
                        env,
                        package_path
                    )
                )

                result["observed"] = (
                    "blocked"
                    if blocked
                    else "unexpected"
                )

                result["detail"] = detail

                matched_expected_error = blocked

            else:

                # Gercek guvenli kurulum fonksiyonunu cagir
                try:

                    install_test_package(
                        env,
                        package_path,
                        target_version,
                        public_key_path
                    )

                    result["observed"] = (
                        "accepted"
                    )

                    result["detail"] = (
                        "Model kurulumu tamamlandi."
                    )

                except (
                    PackageValidationError,
                    RollbackError,
                    sqlite3.DatabaseError
                ) as error:

                    result["observed"] = (
                        "failed"
                        if isinstance(
                            error,
                            sqlite3.DatabaseError
                        )
                        else "rejected"
                    )

                    result["detail"] = str(error)

                    expected_error = (
                        EXPECTED_ERRORS.get(
                            scenario
                        )
                    )

                    if expected_error is not None:

                        error_type, error_text = (
                            expected_error
                        )

                        matched_expected_error = (
                            isinstance(
                                error,
                                error_type
                            )
                            and error_text
                            in str(error)
                        )

            # ==================================
            # DENEY SONRASI MODEL KONTROLU
            # ==================================

            after_state = get_state(env)

            result["after_version"] = (
                after_state.version
            )

            # Model, surum ve hash ayni mi?
            preserved = (
                before_state == after_state
            )

            result["model_preserved"] = (
                preserved
            )

            # Aktif modeli gercekten calistir
            output = run_active_model(
                device_id=DEVICE_ID,
                input_value=10.0,
                state_root=env["state_root"]
            )

            output_values = output.tolist()

            result["active_model_output"] = (
                str(output_values)
            )

            inference_ok = (
                output_values
                == [
                    float(
                        10 * after_state.version
                    )
                ]
            )

            # Normal guncelleme basari kriteri
            if scenario == "normal_update":

                expected_model = (
                    MODEL_DIR / "global_v3.onnx"
                ).read_bytes()

                result["passed"] = (
                    result["observed"]
                    == "accepted"
                    and before_state.version == 1
                    and after_state.version == 3
                    and after_state.model_bytes
                    == expected_model
                    and inference_ok
                )

            # Saldiri ve hata deneyleri
            else:

                result["passed"] = (
                    result["observed"]
                    == expected
                    and matched_expected_error
                    and preserved
                    and inference_ok
                )

    except Exception as error:

        # Beklenmeyen hata, deney basarisi sayilmaz
        result["observed"] = "error"

        result["passed"] = False

        result["detail"] = (
            f"Unexpected error: {error}"
        )

    print(
        f"Beklenen sonuc: "
        f"{result['expected']}"
    )

    print(
        f"Gerceklesen sonuc: "
        f"{result['observed']}"
    )

    print(
        f"Onceki surum: "
        f"{result['before_version']}"
    )

    print(
        f"Sonraki surum: "
        f"{result['after_version']}"
    )

    print(
        f"Aktif model ciktisi: "
        f"{result['active_model_output']}"
    )

    print(
        f"Aciklama: "
        f"{result['detail']}"
    )

    print(
        "DENEY SONUCU:",
        "PASS" if result["passed"] else "FAIL"
    )

    return result


# ==========================================
# CSV RAPORU OLUSTUR
# ==========================================

def save_results(
        results,
        output_dir=RESULTS_DIR):

    output_dir = Path(output_dir)

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path = (
        output_dir / "security_results.csv"
    )

    columns = [
        "scenario",
        "expected",
        "observed",
        "before_version",
        "after_version",
        "model_preserved",
        "active_model_output",
        "passed",
        "detail"
    ]

    with report_path.open(
            "w",
            newline="",
            encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=columns,
            delimiter=";"
        )

        writer.writeheader()

        writer.writerows(results)

    return report_path


# ==========================================
# TUM DENEYLERI CALISTIR
# ==========================================

def run_all_experiments():

    results = []

    for scenario in SCENARIOS:

        result = run_experiment(
            scenario
        )

        results.append(result)

    report_path = save_results(
        results
    )

    passed = sum(
        result["passed"]
        for result in results
    )

    total = len(results)

    print("\n" + "=" * 65)
    print("GUVENLIK DENEYLERI OZETI")
    print("=" * 65)

    for result in results:

        status = (
            "PASS"
            if result["passed"]
            else "FAIL"
        )

        print(
            f"{result['scenario']:<25}"
            f"{status}"
        )

    print("-" * 65)

    print(f"Toplam deney: {total}")

    print(f"Basarili deney: {passed}")

    print(f"Basarisiz deney: {total - passed}")

    print(
        f"Deney basari orani: "
        f"%{passed / total * 100:.2f}"
    )

    print(f"Rapor: {report_path}")

    return passed == total


if __name__ == "__main__":

    if not run_all_experiments():

        raise SystemExit(1)