import numpy as np
import onnxruntime as ort

from client.package_validator import (
    validate_package
)

from client.signature_verifier import (
    TRUSTED_KEY_PATH
)

from client.state_manager import (
    STATE_DIR,
    read_state,
    commit_model
)


# Guvenli OTA model kurulumu
def install_package(
        package_path,
        device_id,
        expected_version,
        state_root=STATE_DIR,
        public_key_path=TRUSTED_KEY_PATH):

    # Cihaz kaydi mevcut mu?
    current_state = read_state(
        device_id,
        state_root
    )

    print(
        f"Mevcut kalici surum: "
        f"v{current_state.version}"
    )

    print("\nGuvenlik kontrolleri baslatiliyor...")

    # DOGRULAMA ZORUNLUDUR
    verified_package = validate_package(
        package_path=package_path,
        expected_version=expected_version,
        public_key_path=public_key_path
    )

    # Imzalanmis metadata icerisindeki surumu al
    new_version = (
        verified_package.metadata["version"]
    )

    print("\nAnti-Rollback kontrolu yapiliyor...")

    # Dogrulanmis ONNX verisini atomik olarak kaydet
    new_state = commit_model(
        device_id=device_id,
        new_version=new_version,
        model_bytes=verified_package.model_bytes,
        state_root=state_root
    )

    print("Anti-Rollback kontrolu: BASARILI")
    print("Atomik model kurulumu: BASARILI")

    print(
        f"Yeni aktif model: v{new_state.version}"
    )

    return new_state


# Veritabanindaki aktif modeli calistir
def run_active_model(
        device_id,
        input_value=10.0,
        state_root=STATE_DIR):

    # Kalici model verisini oku
    state = read_state(
        device_id,
        state_root
    )

    # Aktif ONNX modelini yukle
    session = ort.InferenceSession(
        state.model_bytes,
        providers=["CPUExecutionProvider"]
    )

    input_data = np.array(
        [input_value],
        dtype=np.float32
    )

    result = session.run(
        ["output"],
        {"input": input_data}
    )

    return result[0]