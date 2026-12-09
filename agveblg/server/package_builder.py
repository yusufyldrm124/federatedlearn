import json
import hashlib
import hmac
import zipfile
import tempfile
import time

from pathlib import Path

from cryptography.exceptions import InvalidSignature

from server.key_generator import (
    load_public_key,
    get_key_fingerprint,
    PUBLIC_KEY_PATH
)


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent

# Dosya klasorleri
MODEL_DIR = BASE_DIR / "models"
METADATA_DIR = BASE_DIR / "metadata"
SIGNATURE_DIR = BASE_DIR / "signatures"
PACKAGE_DIR = BASE_DIR / "packages"

PACKAGE_DIR.mkdir(parents=True, exist_ok=True)


# Guvenli OTA paketi olusturma
def build_package(
        version,
        model_dir=MODEL_DIR,
        metadata_dir=METADATA_DIR,
        signature_dir=SIGNATURE_DIR,
        output_dir=PACKAGE_DIR,
        public_key_path=PUBLIC_KEY_PATH):

    # Surum kontrolu
    if type(version) is not int or version < 1:
        raise ValueError("Gecersiz surum numarasi.")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Gerekli dosyalarin konumlari
    model_path = Path(model_dir) / f"global_v{version}.onnx"

    metadata_path = (
        Path(metadata_dir) / f"metadata_v{version}.json"
    )

    signature_path = (
        Path(signature_dir) / f"signature_v{version}.sig"
    )

    # Dosyalar mevcut mu?
    for file_path in [
        model_path,
        metadata_path,
        signature_path
    ]:

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Dosya bulunamadi: {file_path}"
            )

    # Dosyalari binary olarak oku
    model_bytes = model_path.read_bytes()
    metadata_bytes = metadata_path.read_bytes()
    signature_bytes = signature_path.read_bytes()

    # Dijital imza uzunlugunu kontrol et
    if len(signature_bytes) != 64:
        raise ValueError("Gecersiz imza uzunlugu.")

    # Guvenilir acik anahtari yukle
    public_key = load_public_key(public_key_path)

    # Dijital imzayi dogrula
    try:

        public_key.verify(
            signature_bytes,
            metadata_bytes
        )

    except InvalidSignature as error:

        raise ValueError(
            "Dijital imza gecersiz."
        ) from error

    # Imza dogrulandiktan sonra metadata oku
    metadata = json.loads(metadata_bytes)

    # Surum bilgisi kontrolu
    if (
        type(metadata["version"]) is not int
        or metadata["version"] != version
    ):
        raise ValueError("Metadata surumu uyusmuyor.")

    # Dosya ve algoritma bilgilerini kontrol et
    if metadata["format"] != "ONNX":
        raise ValueError("Gecersiz dosya formati.")

    if metadata["model_file"] != "model.onnx":
        raise ValueError("Gecersiz model dosya adi.")

    if metadata["hash_algorithm"] != "SHA-256":
        raise ValueError("Gecersiz hash algoritmasi.")

    if metadata["signature_algorithm"] != "Ed25519":
        raise ValueError("Gecersiz imza algoritmasi.")

    # Anahtar kimligi kontrolu
    key_id = get_key_fingerprint(public_key)

    if metadata["key_id"] != key_id:
        raise ValueError("Anahtar kimligi uyusmuyor.")

    # Modelin SHA-256 degerini hesapla
    actual_hash = hashlib.sha256(
        model_bytes
    ).hexdigest()

    # Model butunlugunu kontrol et
    if not hmac.compare_digest(
            actual_hash,
            metadata["sha256"]):

        raise ValueError(
            "Model SHA-256 degeri uyusmuyor."
        )

    # Dosya boyutunu kontrol et
    if len(model_bytes) != metadata["file_size"]:
        raise ValueError(
            "Model dosya boyutu uyusmuyor."
        )

    # ZIP paketinin kaydedilecegi konum
    package_path = (
        output_dir / f"model_update_v{version}.zip"
    )

    temp_path = None

    try:

        # Gecici ZIP dosyasi olustur
        with tempfile.NamedTemporaryFile(
                dir=output_dir,
                suffix=".tmp",
                delete=False) as temp_file:

            temp_path = Path(temp_file.name)

        # ZIP dosyasini olustur
        with zipfile.ZipFile(
                temp_path,
                mode="w",
                compression=zipfile.ZIP_DEFLATED
        ) as zip_file:

            zip_file.writestr(
                "model.onnx",
                model_bytes
            )

            zip_file.writestr(
                "metadata.json",
                metadata_bytes
            )

            zip_file.writestr(
                "signature.sig",
                signature_bytes
            )

        # ZIP yapisini ve CRC degerlerini kontrol et
        with zipfile.ZipFile(temp_path, "r") as zip_file:

            if zip_file.testzip() is not None:
                raise ValueError("ZIP paketi bozuk.")

        # Basariliysa paketi asil konumuna tasi
        temp_path.replace(package_path)

    finally:

        # Hata durumunda gecici dosyayi temizle
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()

    return package_path


# Ana program
if __name__ == "__main__":

    print("Guvenli OTA paketleri olusturuluyor...\n")

    for version in [1, 2, 3]:

        start_time = time.perf_counter()

        package_path = build_package(version)

        elapsed_time = (
            time.perf_counter() - start_time
        ) * 1000

        package_size = package_path.stat().st_size

        print(f"Model surumu: v{version}")
        print("Dijital imza kontrolu: BASARILI")
        print("SHA-256 kontrolu: BASARILI")
        print("Dosya boyutu kontrolu: BASARILI")
        print(f"Paket adi: {package_path.name}")
        print(f"Paket boyutu: {package_size} byte")
        print(f"Paketleme suresi: {elapsed_time:.4f} ms")
        print(f"Paket konumu: {package_path}")

        print("-" * 65)

    print("Tum OTA paketleri basariyla olusturuldu.")