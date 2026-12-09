import json
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature

from server.key_generator import (
    load_private_key,
    load_public_key,
    get_key_fingerprint,
    PRIVATE_KEY_PATH,
    PUBLIC_KEY_PATH
)

from server.hash_generator import verify_hash


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent

# Dosya klasorleri
METADATA_DIR = BASE_DIR / "metadata"
SIGNATURE_DIR = BASE_DIR / "signatures"
MODEL_DIR = BASE_DIR / "models"

SIGNATURE_DIR.mkdir(parents=True, exist_ok=True)


# Metadata dosyasini imzalama
def sign_metadata(
        metadata_path,
        private_key_path=PRIVATE_KEY_PATH,
        model_dir=MODEL_DIR,
        output_dir=SIGNATURE_DIR):

    metadata_path = Path(metadata_path)
    output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    # Metadata dosyasini binary olarak oku
    metadata_bytes = metadata_path.read_bytes()

    # Metadata bilgilerini JSON olarak oku
    metadata = json.loads(metadata_bytes)

    # Model surumunu al
    version = metadata["version"]

    if type(version) is not int or version < 1:
        raise ValueError("Gecersiz model surumu.")

    # Ozel anahtari yukle
    private_key = load_private_key(private_key_path)

    # Ozel anahtara ait acik anahtari elde et
    public_key = private_key.public_key()

    # Anahtar kimligini kontrol et
    actual_key_id = get_key_fingerprint(public_key)

    if metadata["key_id"] != actual_key_id:
        raise ValueError("Anahtar kimligi uyusmuyor.")

    # Imzalanacak modele ait dosya yolu
    model_path = Path(model_dir) / f"global_v{version}.onnx"

    # Model dosyasinin hash degerini kontrol et
    if not verify_hash(model_path, metadata["sha256"]):
        raise ValueError("Model SHA-256 degeri uyusmuyor.")

    # Dosya boyutunu kontrol et
    if model_path.stat().st_size != metadata["file_size"]:
        raise ValueError("Model dosya boyutu uyusmuyor.")

    # Ed25519 dijital imza olustur
    signature = private_key.sign(metadata_bytes)

    # Imza dosyasinin konumu
    signature_path = output_dir / f"signature_v{version}.sig"

    # Imzayi binary olarak kaydet
    signature_path.write_bytes(signature)

    return signature_path


# Dijital imzayi dogrulama
def verify_signature(
        metadata_path,
        signature_path,
        public_key_path=PUBLIC_KEY_PATH):

    try:

        # Metadata dosyasini oku
        metadata_bytes = Path(metadata_path).read_bytes()

        # Dijital imzayi oku
        signature = Path(signature_path).read_bytes()

        # Imza uzunlugunu kontrol et
        if len(signature) != 64:
            return False

        # Acik anahtari yukle
        public_key = load_public_key(public_key_path)

        # Dijital imzayi dogrula
        public_key.verify(
            signature,
            metadata_bytes
        )

        return True

    except (InvalidSignature, OSError, ValueError, TypeError):

        return False


# Ana program
if __name__ == "__main__":

    print("Dijital imzalama islemleri baslatiliyor...\n")

    for version in [1, 2, 3]:

        metadata_path = METADATA_DIR / f"metadata_v{version}.json"

        start_time = time.perf_counter()

        # Metadata dosyasini imzala
        signature_path = sign_metadata(metadata_path)

        signing_time = (
            time.perf_counter() - start_time
        ) * 1000

        # Imzayi dogrula
        start_time = time.perf_counter()

        result = verify_signature(
            metadata_path,
            signature_path
        )

        verification_time = (
            time.perf_counter() - start_time
        ) * 1000

        print(f"Model surumu: v{version}")
        print(f"Metadata: {metadata_path.name}")
        print(f"Imza: {signature_path.name}")
        print(f"Imza boyutu: {signature_path.stat().st_size} byte")
        print(f"Imzalama islem suresi: {signing_time:.4f} ms")
        print(f"Dogrulama islem suresi: {verification_time:.4f} ms")

        if result:
            print("Imza dogrulama: BASARILI")
        else:
            raise RuntimeError("Imza dogrulama basarisiz.")

        print("-" * 65)

    print("Tum metadata dosyalari basariyla imzalandi.")