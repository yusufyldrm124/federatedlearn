import hashlib
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey
)

from cryptography.hazmat.primitives import serialization


# Projenin ana dizini
BASE_DIR = Path(__file__).resolve().parent.parent

# Anahtarlarin kaydedilecegi klasor
KEY_DIR = BASE_DIR / "keys"

PRIVATE_KEY_PATH = KEY_DIR / "private_key.pem"
PUBLIC_KEY_PATH = KEY_DIR / "public_key.pem"


# Anahtar cifti olusturma
def generate_keys(key_dir=KEY_DIR):

    key_dir = Path(key_dir)
    key_dir.mkdir(parents=True, exist_ok=True)

    private_path = key_dir / "private_key.pem"
    public_path = key_dir / "public_key.pem"

    # Mevcut anahtarlarin uzerine yazilmasini engelle
    if private_path.exists() or public_path.exists():
        raise FileExistsError(
            "Anahtar dosyasi zaten mevcut."
        )

    # Ed25519 ozel anahtar olustur
    private_key = Ed25519PrivateKey.generate()

    # Ozel anahtardan acik anahtar elde et
    public_key = private_key.public_key()

    # Ozel anahtari PEM formatina donustur
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Acik anahtari PEM formatina donustur
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Anahtarlari dosyaya kaydet
    with private_path.open("xb") as file:
        file.write(private_pem)

    with public_path.open("xb") as file:
        file.write(public_pem)

    return private_path, public_path


# Ozel anahtari dosyadan yukle
def load_private_key(file_path=PRIVATE_KEY_PATH):

    with open(file_path, "rb") as file:
        private_key = serialization.load_pem_private_key(
            file.read(),
            password=None
        )

    if not isinstance(private_key, Ed25519PrivateKey):
        raise TypeError("Gecersiz ozel anahtar tipi.")

    return private_key


# Acik anahtari dosyadan yukle
def load_public_key(file_path=PUBLIC_KEY_PATH):

    with open(file_path, "rb") as file:
        public_key = serialization.load_pem_public_key(
            file.read()
        )

    if not isinstance(public_key, Ed25519PublicKey):
        raise TypeError("Gecersiz acik anahtar tipi.")

    return public_key


# Acik anahtarin dijital parmak izini hesapla
def get_key_fingerprint(public_key):

    raw_key = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw
    )

    return hashlib.sha256(raw_key).hexdigest()


if __name__ == "__main__":

    print("Ed25519 anahtarlari olusturuluyor...\n")

    try:
        private_path, public_path = generate_keys()

        print("Private Key olusturuldu.")
        print(f"Konum: {private_path}")

        print("\nPublic Key olusturuldu.")
        print(f"Konum: {public_path}")

    except FileExistsError:
        print("Mevcut anahtarlar korunuyor.")

    public_key = load_public_key()

    fingerprint = get_key_fingerprint(public_key)

    print("\nAlgoritma: Ed25519")
    print(f"Key Fingerprint: {fingerprint}")

    print("\nAnahtar islemleri tamamlandi.")