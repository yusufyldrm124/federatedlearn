import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing


BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "logs" / "ota_database.db"


# Veritabani baglantisi
def get_connection(db_path=DB_PATH):

    connection = sqlite3.connect(db_path)

    connection.row_factory = sqlite3.Row

    return connection


# Veritabanini olustur
def initialize_database(db_path=DB_PATH):

    db_path = Path(db_path)

    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with closing(get_connection(db_path)) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS update_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                current_version INTEGER NOT NULL,
                target_version INTEGER,
                status TEXT NOT NULL,
                message TEXT,
                timestamp TEXT NOT NULL
            )
        """)

        connection.commit()


# Guncelleme sonucunu kaydet
def save_update_log(
        device_id,
        current_version,
        target_version,
        status,
        message,
        db_path=DB_PATH):

    timestamp = datetime.now(
        timezone.utc
    ).isoformat()

    with closing(get_connection(db_path)) as connection:

        cursor = connection.execute("""
            INSERT INTO update_logs (
                device_id,
                current_version,
                target_version,
                status,
                message,
                timestamp
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            device_id,
            current_version,
            target_version,
            status,
            message,
            timestamp
        ))

        connection.commit()

        return cursor.lastrowid


# Guncelleme gecmisini getir
def get_update_history(limit=100, db_path=DB_PATH):

    with closing(get_connection(db_path)) as connection:

        rows = connection.execute("""
            SELECT *
            FROM update_logs
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

        return [dict(row) for row in rows]


# Her cihazin son bildirdigi durumu getir
def get_devices(db_path=DB_PATH):

    with closing(get_connection(db_path)) as connection:

        rows = connection.execute("""
            SELECT *
            FROM update_logs
            WHERE id IN (
                SELECT MAX(id)
                FROM update_logs
                GROUP BY device_id
            )
            ORDER BY device_id
        """).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":

    initialize_database()

    print("OTA veritabani olusturuldu.")
    print(f"Veritabani konumu: {DB_PATH}")