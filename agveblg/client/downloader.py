import requests
import tempfile

from pathlib import Path


# OTA sunucusunun adresi
SERVER_URL = "http://127.0.0.1:8000"

# Baglanti ve okuma zaman asimi
TIMEOUT = (5, 30)

# Maksimum paket boyutu: 128 MiB
MAX_PACKAGE_SIZE = 128 * 1024 * 1024


# HTTP yanitini kontrol et
def check_response(response):

    response.raise_for_status()

    if response.status_code != 200:
        raise ValueError(
            "Beklenmeyen HTTP durum kodu."
        )


# Sunucudaki en yeni surumu ogren
def get_latest_version(
        server_url=SERVER_URL):

    response = requests.get(
        f"{server_url}/latest",
        timeout=TIMEOUT,
        allow_redirects=False
    )

    check_response(response)

    data = response.json()

    if not isinstance(data, dict):
        raise ValueError("Gecersiz sunucu yaniti.")

    version = data.get("version")
    package_size = data.get("package_size")

    # Surum numarasini kontrol et
    if type(version) is not int or version < 1:
        raise ValueError(
            "Gecersiz sunucu surumu."
        )

    # Paket boyutunu kontrol et
    if (
        type(package_size) is not int
        or package_size < 1
        or package_size > MAX_PACKAGE_SIZE
    ):
        raise ValueError(
            "Gecersiz paket boyutu."
        )

    return data


# OTA guncelleme paketini indir
def download_package(
        version,
        expected_size,
        download_dir,
        server_url=SERVER_URL):

    if type(version) is not int or version < 1:
        raise ValueError("Gecersiz surum.")

    if (
        type(expected_size) is not int
        or expected_size < 1
        or expected_size > MAX_PACKAGE_SIZE
    ):
        raise ValueError("Gecersiz paket boyutu.")

    download_dir = Path(download_dir)

    download_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    # Paketin son kayit konumu
    package_path = (
        download_dir / f"model_update_v{version}.zip"
    )

    # Sunucudaki indirme adresi
    download_url = (
        f"{server_url}/download/{version}"
    )

    downloaded_size = 0
    temp_path = None

    try:

        # Paketi parca parca indir
        with requests.get(
                download_url,
                stream=True,
                timeout=TIMEOUT,
                allow_redirects=False,
                headers={
                    "Accept-Encoding": "identity"
                }
        ) as response:

            check_response(response)

            # Dosya turunu kontrol et
            content_type = response.headers.get(
                "Content-Type", ""
            )

            if content_type.split(";")[0].strip().lower() != "application/zip":
                raise ValueError(
                    "Sunucu ZIP dosyasi gondermedi."
                )

            encoding = response.headers.get(
                "Content-Encoding", "identity"
            )

            if encoding.lower() != "identity":
                raise ValueError(
                    "Beklenmeyen icerik kodlamasi."
                )

            # HTTP boyut bilgisi varsa kontrol et
            content_length = response.headers.get(
                "Content-Length"
            )

            if content_length is not None:

                if int(content_length) != expected_size:
                    raise ValueError(
                        "HTTP paket boyutu uyusmuyor."
                    )

            # Gecici dosya olustur
            with tempfile.NamedTemporaryFile(
                    dir=download_dir,
                    suffix=".part",
                    delete=False
            ) as temp_file:

                temp_path = Path(temp_file.name)

                # 64 KiB'lik parcalar halinde indir
                for chunk in response.iter_content(
                        chunk_size=65536):

                    if not chunk:
                        continue

                    downloaded_size += len(chunk)

                    # Boyut sinirini asan dosyayi reddet
                    if (
                        downloaded_size > expected_size
                        or downloaded_size > MAX_PACKAGE_SIZE
                    ):
                        raise ValueError(
                            "Paket boyut siniri asildi."
                        )

                    temp_file.write(chunk)

        # Indirilen dosyanin boyutunu kontrol et
        if downloaded_size != expected_size:

            raise ValueError(
                "Paket eksik indirildi."
            )

        # Tamamlanan dosyayi son konuma tasi
        temp_path.replace(package_path)

        return package_path

    finally:

        # Hata durumunda gecici dosyayi temizle
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


# Guncelleme raporunu sunucuya gonder
def report_result(
        device_id,
        current_version,
        target_version,
        status,
        message,
        server_url=SERVER_URL):

    report = {
        "device_id": device_id,
        "current_version": current_version,
        "target_version": target_version,
        "status": status,
        "message": message
    }

    response = requests.post(
        f"{server_url}/report",
        json=report,
        timeout=TIMEOUT,
        allow_redirects=False
    )

    check_response(response)

    data = response.json()

    if (
        not isinstance(data, dict)
        or data.get("success") is not True
    ):
        raise ValueError("Rapor kaydedilemedi.")

    return data