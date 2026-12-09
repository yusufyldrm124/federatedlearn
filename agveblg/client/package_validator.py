import json
import re
import stat
import zipfile
import platform

from pathlib import Path
from dataclasses import dataclass

from datetime import (
    datetime,
    timezone,
    timedelta
)

from client.signature_verifier import (
    load_trusted_key,
    verify_signature,
    get_key_fingerprint,
    TRUSTED_KEY_PATH
)

from client.hash_verifier import (
    verify_model_hash,
    verify_model_size
)

from client.model_validator import validate_model


# Boyut sinirlari
MAX_ZIP_SIZE = 128 * 1024 * 1024
MAX_MODEL_SIZE = 128 * 1024 * 1024
MAX_METADATA_SIZE = 64 * 1024


# ZIP icerisinde bulunmasi gereken dosyalar
REQUIRED_FILES = {
    "model.onnx",
    "metadata.json",
    "signature.sig"
}


# Paket dogrulama hatasi
class PackageValidationError(ValueError):
    pass


# Dogrulanmis paket bilgileri
@dataclass
class VerifiedPackage:

    metadata: dict
    model_bytes: bytes


# ZIP dosyasini guvenli sekilde oku
def read_zip_file(package, name, max_size):

    info = package.getinfo(name)

    if info.file_size > max_size:
        raise PackageValidationError(
            f"Dosya boyut siniri asildi: {name}"
        )

    with package.open(info, "r") as file:

        data = file.read(max_size + 1)

    if (
        len(data) > max_size
        or len(data) != info.file_size
    ):
        raise PackageValidationError(
            f"Gecersiz dosya boyutu: {name}"
        )

    return data


# Metadata bilgilerini kontrol et
def validate_metadata(
        metadata,
        expected_version,
        public_key,
        device_platform):

    if not isinstance(metadata, dict):
        raise PackageValidationError(
            "Gecersiz metadata yapisi."
        )

    # Model kimligi
    if metadata.get("model_name") != "global_model":
        raise PackageValidationError(
            "Gecersiz model adi."
        )

    # Surum kontrolu
    version = metadata.get("version")

    if (
        type(version) is not int
        or version < 1
        or version != expected_version
    ):
        raise PackageValidationError(
            "Metadata surumu uyusmuyor."
        )

    # Federated tur kontrolu
    round_number = metadata.get("federated_round")

    if (
        type(round_number) is not int
        or round_number < 0
    ):
        raise PackageValidationError(
            "Gecersiz federated tur numarasi."
        )

    # Dosya formati
    if metadata.get("format") != "ONNX":
        raise PackageValidationError(
            "Gecersiz model formati."
        )

    if metadata.get("model_file") != "model.onnx":
        raise PackageValidationError(
            "Gecersiz model dosya adi."
        )

    # Algoritma kontrolu
    if metadata.get("hash_algorithm") != "SHA-256":
        raise PackageValidationError(
            "Gecersiz hash algoritmasi."
        )

    if metadata.get("signature_algorithm") != "Ed25519":
        raise PackageValidationError(
            "Gecersiz imza algoritmasi."
        )

    # Anahtar kimligi
    actual_key_id = get_key_fingerprint(
        public_key
    )

    if metadata.get("key_id") != actual_key_id:
        raise PackageValidationError(
            "Anahtar kimligi uyusmuyor."
        )

    # Hash yapisi
    expected_hash = metadata.get("sha256")

    if (
        not isinstance(expected_hash, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            expected_hash
        )
    ):
        raise PackageValidationError(
            "Gecersiz SHA-256 degeri."
        )

    # Dosya boyutu
    file_size = metadata.get("file_size")

    if (
        type(file_size) is not int
        or file_size < 1
        or file_size > MAX_MODEL_SIZE
    ):
        raise PackageValidationError(
            "Gecersiz model dosya boyutu."
        )

    # Zaman bilgilerini oku
    try:

        created_at = datetime.fromisoformat(
            metadata["created_at"]
        )

        expires_at = datetime.fromisoformat(
            metadata["expires_at"]
        )

    except (KeyError, ValueError, TypeError):

        raise PackageValidationError(
            "Gecersiz zaman damgasi."
        )

    # Zaman dilimi kontrolu
    if (
        created_at.utcoffset() != timedelta(0)
        or expires_at.utcoffset() != timedelta(0)
    ):
        raise PackageValidationError(
            "Zaman bilgileri UTC olmali."
        )

    now = datetime.now(timezone.utc)

    # Gelecekte olusturulmus paket kontrolu
    if created_at > now + timedelta(minutes=5):
        raise PackageValidationError(
            "Paket olusturulma zamani gecersiz."
        )

    # Gecerlilik araligi kontrolu
    if expires_at <= created_at:
        raise PackageValidationError(
            "Gecersiz zaman araligi."
        )

    # Paketin suresi dolmus mu?
    if now >= expires_at:
        raise PackageValidationError(
            "Paketin gecerlilik suresi dolmus."
        )

    # Cihaz uyumlulugu
    devices = metadata.get(
        "compatible_devices"
    )

    if (
        not isinstance(devices, list)
        or not all(
            isinstance(device, str)
            for device in devices
        )
        or device_platform not in devices
    ):
        raise PackageValidationError(
            "Paket cihaz ile uyumlu degil."
        )


# OTA paketinin tum kontrollerini yap
def validate_package(
        package_path,
        expected_version,
        public_key_path=TRUSTED_KEY_PATH,
        device_platform=None):

    package_path = Path(package_path)

    if device_platform is None:

        device_platform = (
            platform.system().lower()
        )

    if (
        type(expected_version) is not int
        or expected_version < 1
    ):
        raise PackageValidationError(
            "Gecersiz hedef surum."
        )

    try:

        if not package_path.is_file():
            raise PackageValidationError(
                "Paket bulunamadi."
            )

        if package_path.stat().st_size > MAX_ZIP_SIZE:
            raise PackageValidationError(
                "ZIP boyut siniri asildi."
            )

        # ZIP paketini ac
        with zipfile.ZipFile(
                package_path, "r") as package:

            # Paket icerigini kontrol et
            infos = package.infolist()

            names = [
                info.filename
                for info in infos
            ]

            if (
                len(names) != 3
                or set(names) != REQUIRED_FILES
            ):
                raise PackageValidationError(
                    "Gecersiz ZIP icerigi."
                )

            for info in infos:

                if (
                    info.is_dir()
                    or stat.S_ISLNK(
                        info.external_attr >> 16
                    )
                    or info.flag_bits & 1
                    or info.compress_type not in (
                        zipfile.ZIP_STORED,
                        zipfile.ZIP_DEFLATED
                    )
                ):
                    raise PackageValidationError(
                        "Guvenli olmayan ZIP girdisi."
                    )

            # Metadata ve imzayi oku
            metadata_bytes = read_zip_file(
                package,
                "metadata.json",
                MAX_METADATA_SIZE
            )

            signature_bytes = read_zip_file(
                package,
                "signature.sig",
                64
            )

            print("ZIP yapisi: BASARILI")

            # Guvenilir acik anahtari yukle
            public_key = load_trusted_key(
                public_key_path
            )

            # Dijital imzayi dogrula
            if not verify_signature(
                    metadata_bytes,
                    signature_bytes,
                    public_key):

                raise PackageValidationError(
                    "Dijital imza gecersiz."
                )

            print("Ed25519 imza kontrolu: BASARILI")

            # Imza basarili olduktan sonra JSON oku
            metadata = json.loads(
                metadata_bytes
            )

            # Metadata kontrolleri
            validate_metadata(
                metadata,
                expected_version,
                public_key,
                device_platform
            )

            print("Metadata kontrolu: BASARILI")
            print("Anahtar kimligi: BASARILI")
            print("Gecerlilik suresi: BASARILI")
            print("Cihaz uyumlulugu: BASARILI")

            # ONNX dosyasini oku
            model_bytes = read_zip_file(
                package,
                "model.onnx",
                metadata["file_size"]
            )

            # SHA-256 kontrolu
            if not verify_model_hash(
                    model_bytes,
                    metadata["sha256"]):

                raise PackageValidationError(
                    "SHA-256 butunluk kontrolu basarisiz."
                )

            print("SHA-256 kontrolu: BASARILI")

            # Dosya boyutu kontrolu
            if not verify_model_size(
                    model_bytes,
                    metadata["file_size"]):

                raise PackageValidationError(
                    "Model dosya boyutu uyusmuyor."
                )

            print("Dosya boyutu: BASARILI")

            # ONNX Runtime testi
            validate_model(
                model_bytes,
                metadata["version"]
            )

            print("ONNX Runtime testi: BASARILI")

        return VerifiedPackage(
            metadata=metadata,
            model_bytes=model_bytes
        )

    except PackageValidationError:

        raise

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        NotImplementedError,
        EOFError,
        zipfile.BadZipFile
    ) as error:

        raise PackageValidationError(
            f"Paket dogrulama hatasi: {error}"
        ) from error