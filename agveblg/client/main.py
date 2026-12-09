import argparse
import re
import time
import sqlite3
import requests

from pathlib import Path

from client.downloader import (
    get_latest_version,
    download_package,
    report_result
)

from client.package_validator import (
    validate_package,
    PackageValidationError
)

from client.version_checker import RollbackError

from client.state_manager import (
    STATE_DIR,
    read_state
)

from client.updater import (
    install_package,
    run_active_model
)


BASE_DIR = Path(__file__).resolve().parent.parent

DOWNLOAD_DIR = BASE_DIR / "downloads"


# Istemcinin ana calisma fonksiyonu
def run_client(
        device_id="OTA-Client-01",
        current_version=1,
        verify=False,
        install=False,
        state_root=STATE_DIR):

    # Cihaz kimligini kontrol et
    if not re.fullmatch(
            r"[A-Za-z0-9_-]{1,64}",
            device_id):

        raise ValueError("Gecersiz cihaz kimligi.")

    # Kurulum modunda surumu veritabanindan oku
    if install:

        try:

            state = read_state(
                device_id,
                state_root
            )

            current_version = state.version

        except (
            ValueError,
            OSError,
            sqlite3.Error
        ) as error:

            print(f"Kalici durum hatasi: {error}")

            return "failed"

    else:

        # Eski indirme ve dogrulama modlari
        if (
            type(current_version) is not int
            or current_version < 0
        ):
            raise ValueError(
                "Gecersiz mevcut surum."
            )

    target_version = None

    print("=" * 60)
    print("SECURE FEDERATED OTA CLIENT")
    print("=" * 60)

    print(f"Cihaz kimligi: {device_id}")

    print(
        f"Mevcut model surumu: "
        f"v{current_version}"
    )

    if install:

        print("Mod: Guvenli model kurulumu")

    elif verify:

        print("Mod: Indirme ve dogrulama")

    else:

        print("Mod: Yalnizca indirme")

    try:

        print("\nSunucuya baglaniliyor...")

        # Sunucudaki en yeni surumu ogren
        latest_data = get_latest_version()

        target_version = latest_data["version"]

        package_size = latest_data["package_size"]

        print("Sunucu baglantisi: BASARILI")

        print(
            f"Sunucudaki en yeni surum: "
            f"v{target_version}"
        )

        # SENARYO 1: Guncelleme yok
        if target_version == current_version:

            status = "no_update"

            message = "Model zaten guncel."

            print(message)

        # SENARYO 2: Eski surum
        elif target_version < current_version:

            status = "rejected"

            message = (
                "Anti-Rollback: "
                "Sunucu daha eski bir surum bildirdi."
            )

            print(message)

        # SENARYO 3: Yeni guncelleme
        else:

            print("\nYeni guncelleme bulundu!")

            print(f"Hedef surum: v{target_version}")

            print(f"Paket boyutu: {package_size} byte")

            device_download_dir = (
                DOWNLOAD_DIR / device_id
            )

            print("\nPaket indiriliyor...")

            start_time = time.perf_counter()

            package_path = download_package(
                version=target_version,
                expected_size=package_size,
                download_dir=device_download_dir
            )

            download_time = (
                time.perf_counter() - start_time
            ) * 1000

            print("Paket indirme: BASARILI")

            print(f"Dosya konumu: {package_path}")

            print(
                f"Indirme suresi: "
                f"{download_time:.4f} ms"
            )

            # ====================================
            # GUVENLI MODEL KURULUMU
            # ====================================
            if install:

                print("\n" + "=" * 60)
                print("GUVENLI MODEL GUNCELLEMESI")
                print("=" * 60)

                start_time = time.perf_counter()

                # Dogrulama ve kurulum
                new_state = install_package(
                    package_path=package_path,
                    device_id=device_id,
                    expected_version=target_version,
                    state_root=state_root
                )

                update_time = (
                    time.perf_counter() - start_time
                ) * 1000

                # Kalici surum basariyla degisti
                current_version = new_state.version

                status = "success"

                message = (
                    f"v{current_version} modeli "
                    "guvenli sekilde kuruldu."
                )

                print(
                    f"Guncelleme suresi: "
                    f"{update_time:.4f} ms"
                )

                # Aktif modeli tekrar calistir
                try:

                    result = run_active_model(
                        device_id=device_id,
                        input_value=10.0,
                        state_root=state_root
                    )

                    print("\nAktif model testi:")
                    print("Giris: 10")
                    print(f"Cikis: {result}")

                except Exception as error:

                    # Kurulum zaten tamamlandi.
                    # Sonraki gosterim testi ayri bir islemdir.
                    message += (
                        f" Kurulum sonrasi test hatasi: "
                        f"{error}"
                    )

                    print(message)

            # ====================================
            # SADECE GUVENLIK DOGRULAMASI
            # ====================================
            elif verify:

                print("\nGuvenlik kontrolleri baslatiliyor...")

                start_time = time.perf_counter()

                verified_package = validate_package(
                    package_path=package_path,
                    expected_version=target_version
                )

                verification_time = (
                    time.perf_counter() - start_time
                ) * 1000

                print(
                    "Tum guvenlik kontrolleri BASARILI."
                )

                print(
                    f"Dogrulanan surum: "
                    f"v{verified_package.metadata['version']}"
                )

                print(
                    f"Dogrulama suresi: "
                    f"{verification_time:.4f} ms"
                )

                print("Paket kurulum icin hazir.")

                status = "downloaded"

                message = (
                    f"v{target_version} paketi indirildi "
                    "ve guvenlik kontrollerinden gecti. "
                    "Kurulum bekleniyor."
                )

            # ====================================
            # SADECE INDIRME
            # ====================================
            else:

                print(
                    "Guvenlik dogrulamasi ve "
                    "kurulum henuz yapilmadi."
                )

                status = "downloaded"

                message = (
                    f"v{target_version} paketi indirildi. "
                    "Guvenlik kontrolu bekleniyor."
                )

    # Guvenlik hatalari
    except (
        PackageValidationError,
        RollbackError
    ) as error:

        status = "rejected"

        message = str(error)

        print(f"\nGUVENLIK HATASI: {message}")

        print("Guncelleme paketi reddedildi.")

    # Baglanti ve sistem hatalari
    except (
        requests.RequestException,
        ValueError,
        OSError,
        sqlite3.Error,
        RuntimeError
    ) as error:

        status = "failed"

        message = str(error)

        print(f"\nHATA: {message}")

    # Kurulum modunda gercek aktif surumu tekrar oku
    if install:

        try:

            current_version = read_state(
                device_id,
                state_root
            ).version

        except (
            ValueError,
            OSError,
            sqlite3.Error
        ) as error:

            print(
                f"Aktif surum okunamadi: {error}"
            )

            return "failed"

    # Sunucuya rapor gonder
    try:

        print("\nSunucuya rapor gonderiliyor...")

        report_result(
            device_id=device_id,
            current_version=current_version,
            target_version=target_version,
            status=status,
            message=message[:1000]
        )

        print("Rapor basariyla gonderildi.")

    except (
        requests.RequestException,
        ValueError,
        OSError
    ) as error:

        print(f"Rapor gonderilemedi: {error}")

    # Islem sonucu
    print("\n" + "=" * 60)
    print("GUNCELLEME ISLEM SONUCU")
    print("=" * 60)

    print(f"Cihaz kimligi: {device_id}")

    print(f"Islem durumu: {status}")

    if install:

        print(
            f"Kalici aktif model surumu: "
            f"v{current_version}"
        )

    else:

        print(
            f"Simule edilen mevcut surum: "
            f"v{current_version}"
        )

    if target_version is not None:

        print(
            f"Hedef model surumu: "
            f"v{target_version}"
        )

    print(f"Aciklama: {message}")

    print("=" * 60)

    return status


# Ana program
if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Secure Federated OTA Client"
    )

    parser.add_argument(
        "--device-id",
        default="OTA-Client-01"
    )

    parser.add_argument(
        "--current-version",
        type=int,
        default=None
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--verify",
        action="store_true",
        help="Paketi indir ve dogrula"
    )

    mode.add_argument(
        "--install",
        action="store_true",
        help="Paketi dogrula ve guvenli sekilde kur"
    )

    args = parser.parse_args()

    # Kurulumda disaridan surum degistirilemez
    if (
        args.install
        and args.current_version is not None
    ):

        parser.error(
            "--install modunda mevcut surum "
            "veritabanindan okunur."
        )

    current_version = (
        1 if args.current_version is None
        else args.current_version
    )

    result = run_client(
        device_id=args.device_id,
        current_version=current_version,
        verify=args.verify,
        install=args.install
    )

    if result in ("failed", "rejected"):

        raise SystemExit(1)