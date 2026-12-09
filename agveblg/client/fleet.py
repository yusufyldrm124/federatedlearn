import argparse
import sqlite3
import time
import requests

from pathlib import Path

from client.downloader import (
    SERVER_URL,
    TIMEOUT,
    check_response,
    get_latest_version,
    download_package,
    report_result
)

from client.state_manager import (
    initialize_state,
    read_state
)

from client.updater import (
    install_package,
    run_active_model
)

from client.package_validator import (
    PackageValidationError
)

from client.version_checker import RollbackError


BASE_DIR = Path(__file__).resolve().parent.parent

DOWNLOAD_DIR = BASE_DIR / "downloads"

ROLLOUT_STAGES = (10, 30, 50, 100)

DEVICE_IDS = tuple(
    f"Canary-{i:02d}"
    for i in range(1, 11)
)


# Sunucudaki dagitim durumunu ogren
def get_rollout():

    response = requests.get(
        f"{SERVER_URL}/rollout",
        timeout=TIMEOUT,
        allow_redirects=False
    )

    check_response(response)

    return response.json()


# Sunucudaki dagitim oranini degistir
def set_rollout(version, percentage):

    response = requests.post(
        f"{SERVER_URL}/rollout",
        json={
            "version": version,
            "percentage": percentage
        },
        timeout=TIMEOUT,
        allow_redirects=False
    )

    check_response(response)

    return response.json()


# 10 farkli istemciyi hazirla
def prepare_devices():

    print("\nSanal istemciler hazirlaniyor...\n")

    for device_id in DEVICE_IDS:

        state = initialize_state(
            device_id
        )

        print(
            f"{device_id} | "
            f"Aktif model: v{state.version}"
        )


# Tek bir istemciyi guncelle
def update_device(
        device_id,
        target_version):

    print("\n" + "-" * 60)

    print(f"Cihaz: {device_id}")

    current_version = None

    start_time = time.perf_counter()

    # Cihaza ozel sunucu adresi
    device_server_url = (
        f"{SERVER_URL}/rollout/{device_id}"
    )

    try:

        # Gercek kalici surumu oku
        state = read_state(device_id)

        current_version = state.version

        print(
            f"Mevcut surum: "
            f"v{current_version}"
        )

        # Sunucudan cihaza uygun guncellemeyi al
        latest = get_latest_version(
            server_url=device_server_url
        )

        # Dagitim sirasinda hedef surum degismemeli
        if latest["version"] != target_version:

            raise ValueError(
                "Dagitim hedef surumu degismis."
            )

        # Eski surum kurulmasini engelle
        if current_version > target_version:

            raise RollbackError(
                "Anti-Rollback: Hedef surum eski."
            )

        # Cihaz zaten guncelse indirme yapma
        if current_version == target_version:

            status = "no_update"

            message = "Cihaz zaten hedef surumde."

        else:

            # Paketi indir
            package_path = download_package(
                version=target_version,
                expected_size=latest["package_size"],
                download_dir=DOWNLOAD_DIR / device_id,
                server_url=device_server_url
            )

            # Dogrula ve atomik olarak kur
            new_state = install_package(
                package_path=package_path,
                device_id=device_id,
                expected_version=target_version
            )

            current_version = new_state.version

            status = "success"

            message = (
                f"v{target_version} basariyla kuruldu."
            )

        # Aktif surumu yeniden oku
        final_state = read_state(device_id)

        current_version = final_state.version

        if current_version != target_version:

            raise RuntimeError(
                "Aktif model hedef surume ulasmadi."
            )

        # Gercek aktif ONNX modelini calistir
        output = run_active_model(
            device_id=device_id,
            input_value=10.0
        )

        expected_output = [
            float(10 * target_version)
        ]

        if output.tolist() != expected_output:

            raise RuntimeError(
                "Aktif model testi basarisiz."
            )

        print(f"Model girdisi: 10")

        print(f"Model ciktisi: {output}")

    except (
        PackageValidationError,
        RollbackError
    ) as error:

        status = "rejected"

        message = str(error)

    except (
        requests.RequestException,
        ValueError,
        OSError,
        sqlite3.Error,
        RuntimeError
    ) as error:

        status = "failed"

        message = str(error)

    # Gercek aktif surumu raporla
    try:

        current_version = read_state(
            device_id
        ).version

        report_result(
            device_id=device_id,
            current_version=current_version,
            target_version=target_version,
            status=status,
            message=message[:1000]
        )

    except Exception as error:

        print(
            f"Durum okunamadi veya "
            f"rapor gonderilemedi: {error}"
        )

        return False

    elapsed = (
        time.perf_counter() - start_time
    ) * 1000

    print(f"Islem durumu: {status}")

    print(f"Aciklama: {message}")

    print(f"Aktif surum: v{current_version}")

    print(f"Islem suresi: {elapsed:.4f} ms")

    return (
        status in ("success", "no_update")
        and current_version == target_version
    )


# Belirli bir dagitim asamasini calistir
def run_stage(
        target_version,
        percentage):

    count = (
        len(DEVICE_IDS) * percentage // 100
    )

    selected_devices = DEVICE_IDS[:count]

    print("\n" + "=" * 60)

    print(f"CANARY DEPLOYMENT: %{percentage}")

    print(
        f"Secilen cihaz sayisi: "
        f"{len(selected_devices)}"
    )

    print(f"Hedef surum: v{target_version}")

    print("=" * 60)

    successful = 0

    for device_id in selected_devices:

        result = update_device(
            device_id,
            target_version
        )

        if not result:

            print("\nDAGITIM DURDURULDU.")

            print(
                f"Basarisiz cihaz: {device_id}"
            )

            print(
                "Sonraki dagitim asamasina "
                "gecilmeyecek."
            )

            return False

        successful += 1

    print("\nDagitim asamasi basarili.")

    print(
        f"Guncel cihaz: "
        f"{successful}/{count}"
    )

    return True


# Butun kademeli dagitimi yonet
def run_rollout(target_version=3):

    if type(target_version) is not int or target_version < 1:
        raise ValueError("Gecersiz hedef surum.")

    print("=" * 60)
    print("SECURE FEDERATED OTA - FLEET MANAGER")
    print("=" * 60)

    print(f"Toplam istemci: {len(DEVICE_IDS)}")
    print(f"Hedef surum: v{target_version}")

    prepare_devices()

    # Onceki dagitim durumunu ogren
    policy = get_rollout()

    # Yarım kalan dagitim varsa ayni asamadan devam et
    if (
        policy["active"]
        and policy["version"] == target_version
    ):

        start_index = ROLLOUT_STAGES.index(
            policy["percentage"]
        )

        stages = ROLLOUT_STAGES[start_index:]

    else:

        stages = ROLLOUT_STAGES

    # Dagitimi sirasiyla genislet
    for percentage in stages:

        # Sunucuda bu asamayi etkinlestir
        set_rollout(
            target_version,
            percentage
        )

        # Secilen cihazlari guncelle
        success = run_stage(
            target_version,
            percentage
        )

        # Bir cihaz basarisizsa ilerleme
        if not success:

            print(
                "\nKademeli dagitim tamamlanamadi."
            )

            return False

    # Tum cihazlarin kalici surumlerini kontrol et
    print("\n" + "=" * 60)

    print("NIHAI CIHAZ DURUMLARI")

    print("=" * 60)

    all_updated = True

    for device_id in DEVICE_IDS:

        state = read_state(device_id)

        print(
            f"{device_id}: "
            f"v{state.version}"
        )

        if state.version != target_version:

            all_updated = False

    if all_updated:

        print("\nTUM CIHAZLAR BASARIYLA GUNCELLENDI.")

        print("Dagitim orani: %100")

    else:

        print("Tum cihazlar hedef surume ulasamadi.")

    return all_updated


# Ana program
if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Secure Federated OTA Fleet Manager"
    )

    parser.add_argument(
        "--target-version",
        type=int,
        default=3
    )

    args = parser.parse_args()

    try:

        result = run_rollout(
            args.target_version
        )

    except Exception as error:

        print(f"Dagitim hatasi: {error}")

        result = False

    if not result:

        raise SystemExit(1)