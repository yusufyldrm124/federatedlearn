import pytest

from cryptography.exceptions import InvalidSignature

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey
)

from server.key_generator import (
    generate_keys,
    load_private_key,
    load_public_key,
    get_key_fingerprint
)


# Her test icin ayri anahtar cifti olustur
@pytest.fixture
def key_pair(tmp_path):

    private_path, public_path = generate_keys(tmp_path)

    private_key = load_private_key(private_path)
    public_key = load_public_key(public_path)

    return private_key, public_key


# TEST 1: Anahtar dosyalari olusuyor mu?
def test_key_generation(tmp_path):

    private_path, public_path = generate_keys(tmp_path)

    assert private_path.is_file()
    assert public_path.is_file()

    print("Anahtar dosyalari basariyla olusturuldu.")


# TEST 2: Anahtar cifti eslesiyor mu?
def test_key_pair_matching(key_pair):

    private_key, public_key = key_pair

    derived_public_key = private_key.public_key()

    fingerprint_1 = get_key_fingerprint(
        derived_public_key
    )

    fingerprint_2 = get_key_fingerprint(
        public_key
    )

    assert fingerprint_1 == fingerprint_2

    print("Anahtar cifti birbiriyle uyumlu.")


# TEST 3: Gecerli imza dogrulanabiliyor mu?
def test_valid_signature(key_pair):

    private_key, public_key = key_pair

    message = b"Federated OTA Update Version 2"

    signature = private_key.sign(message)

    public_key.verify(signature, message)

    assert len(signature) == 64

    print("Gecerli dijital imza dogrulandi.")


# TEST 4: Degistirilmis veri reddediliyor mu?
def test_tampered_message(key_pair):

    private_key, public_key = key_pair

    message = b"Federated OTA Update Version 2"

    signature = private_key.sign(message)

    tampered_message = b"Federated OTA Update Version 9"

    with pytest.raises(InvalidSignature):

        public_key.verify(
            signature,
            tampered_message
        )

    print("Degistirilmis veri reddedildi.")


# TEST 5: Yanlis acik anahtar reddediliyor mu?
def test_wrong_public_key(key_pair):

    private_key, public_key = key_pair

    message = b"Secure ONNX Update"

    signature = private_key.sign(message)

    wrong_private_key = Ed25519PrivateKey.generate()

    wrong_public_key = wrong_private_key.public_key()

    with pytest.raises(InvalidSignature):

        wrong_public_key.verify(
            signature,
            message
        )

    print("Yanlis acik anahtar reddedildi.")


# TEST 6: Mevcut anahtarlar korunuyor mu?
def test_prevent_key_overwrite(tmp_path):

    private_path, public_path = generate_keys(tmp_path)

    original_private = private_path.read_bytes()
    original_public = public_path.read_bytes()

    with pytest.raises(FileExistsError):
        generate_keys(tmp_path)

    assert private_path.read_bytes() == original_private
    assert public_path.read_bytes() == original_public

    print("Mevcut anahtarlar korundu.")