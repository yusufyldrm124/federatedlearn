import argparse
import hashlib
import hmac
import re
import sqlite3

from pathlib import Path
from dataclasses import dataclass
from contextlib import closing

from client.version_checker import check_new_version
from client.model_validator import validate_model


BASE_DIR = Path(__file__).resolve().parent.parent

STATE_DIR = BASE_DIR / "client_state"

# Baslangicta guvenilir olarak kabul edilen model
BOOTSTRAP_MODEL = BASE_DIR / "models" / "global_v1.onnx"


# Kalici istemci durumu
@dataclass(frozen=True)
class ClientState:

    version: int
    model_bytes: bytes
    sha256: str


# Cihaza ait veritabani yolunu belirle
def get_state_path(
        device_id,
        state_root=STATE_DIR):

    if not re.fullmatch(
            r"[A-Za-z0-9_-]{1,64}",
            device_id):

        raise ValueError("Gecersiz cihaz kimligi.")

    return (
        Path(state_root)
        / f"device-{device_id.lower()}.db"
    )


# Veritabani baglantisi
def get_connection(db_path):

    connection = sqlite3.connect(
        db_path,
        timeout=10
    )

    connection.execute(
        "PRAGMA synchronous=FULL"
    )

    return connection


# Veritabanindan aktif modeli oku
def read_from_connection(connection):

    row = connection.execute("""
        SELECT version, model_data, sha256
        FROM active_model
        WHERE id = 1
    """).fetchone()

    if row is None:

        raise ValueError(
            "Aktif model kaydi bulunamadi."
        )

    version, model_bytes, expected_hash = row

    # Yerel model butunlugunu kontrol et
    actual_hash = hashlib.sha256(
        model_bytes
    ).hexdigest()

    if not hmac.compare_digest(
            actual_hash,
            expected_hash):

        raise ValueError(
            "Yerel model butunlugu bozulmus."
        )

    return ClientState(
        version=version,
        model_bytes=model_bytes,
        sha256=expected_hash
    )


# Kalici istemci durumunu oku
def read_state(
        device_id,
        state_root=STATE_DIR):

    db_path = get_state_path(
        device_id,
        state_root
    )

    if not db_path.is_file():

        raise FileNotFoundError(
            "Cihaz baslatilmamis. "
            "Once state_manager ile baslatin."
        )

    with closing(
            get_connection(db_path)
    ) as connection:

        return read_from_connection(
            connection
        )


# Istemciyi ilk kez baslat
def initialize_state(
        device_id,
        state_root=STATE_DIR,
        bootstrap_model=BOOTSTRAP_MODEL):

    db_path = get_state_path(
        device_id,
        state_root
    )

    # Mevcut cihazi kesinlikle sifirlama
    if db_path.exists():

        return read_state(
            device_id,
            state_root
        )

    # Guvenilir baslangic modelini oku
    model_bytes = Path(
        bootstrap_model
    ).read_bytes()

    # Baslangic modelinin calistigini kontrol et
    validate_model(
        model_bytes,
        version=1
    )

    model_hash = hashlib.sha256(
        model_bytes
    ).hexdigest()

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with closing(
            get_connection(db_path)
    ) as connection:

        with connection:

            connection.execute(
                "BEGIN IMMEDIATE"
            )

            # Aktif model tablosunu olustur
            connection.execute("""
                CREATE TABLE IF NOT EXISTS active_model (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    version INTEGER NOT NULL CHECK(version >= 1),
                    model_data BLOB NOT NULL,
                    sha256 TEXT NOT NULL
                )
            """)

            # Baslangic modelini kaydet
            connection.execute("""
                INSERT OR IGNORE INTO active_model (
                    id,
                    version,
                    model_data,
                    sha256
                )
                VALUES (1, ?, ?, ?)
            """, (
                1,
                sqlite3.Binary(model_bytes),
                model_hash
            ))

            state = read_from_connection(
                connection
            )

    return state


# Dogrulanmis modeli atomik olarak kaydet
def commit_model(
        device_id,
        new_version,
        model_bytes,
        state_root=STATE_DIR):

    db_path = get_state_path(
        device_id,
        state_root
    )

    if not db_path.is_file():

        raise FileNotFoundError(
            "Cihaz veritabani bulunamadi."
        )

    model_hash = hashlib.sha256(
        model_bytes
    ).hexdigest()

    with closing(
            get_connection(db_path)
    ) as connection:

        with connection:

            # Yazma islemini kilitle
            connection.execute(
                "BEGIN IMMEDIATE"
            )

            # En son aktif durumu yeniden oku
            current_state = read_from_connection(
                connection
            )

            # Anti-Rollback kontrolunu tekrar yap
            check_new_version(
                current_state.version,
                new_version
            )

            # Model ve surumu tek islemde guncelle
            cursor = connection.execute("""
                UPDATE active_model
                SET version = ?,
                    model_data = ?,
                    sha256 = ?
                WHERE id = 1
            """, (
                new_version,
                sqlite3.Binary(model_bytes),
                model_hash
            ))

            if cursor.rowcount != 1:

                raise RuntimeError(
                    "Model kaydi guncellenemedi."
                )

            state = read_from_connection(
                connection
            )

        # Buraya gelindiginde COMMIT tamamlanmistir

    return state


# Ana program
if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="OTA Client State Manager"
    )

    parser.add_argument(
        "--device-id",
        default="OTA-Client-01"
    )

    parser.add_argument(
        "--show",
        action="store_true",
        help="Mevcut cihaz durumunu goster"
    )

    args = parser.parse_args()

    if args.show:

        state = read_state(
            args.device_id
        )

    else:

        state = initialize_state(
            args.device_id
        )

    print(f"Cihaz: {args.device_id}")

    print(f"Aktif model surumu: v{state.version}")

    print(f"Model boyutu: {len(state.model_bytes)} byte")

    print(f"SHA-256: {state.sha256}")

    print(
        f"Veritabani: "
        f"{get_state_path(args.device_id)}"
    )