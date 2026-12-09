import sqlite3

from pathlib import Path
from contextlib import closing
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field


# Dagitim asamalari
ROLLOUT_STAGES = (10, 30, 50, 100)

# 10 farkli sanal istemci
DEVICE_IDS = tuple(
    f"Canary-{i:02d}"
    for i in range(1, 11)
)


# Dagitim isteginin yapisi
class RolloutRequest(BaseModel):

    version: int = Field(ge=1)

    percentage: Literal[10, 30, 50, 100]


# Dagitim tablosunu olustur
def initialize_rollout(db_path):

    with closing(
        sqlite3.connect(db_path)
    ) as connection:

        with connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS rollout_policy (
                    id INTEGER PRIMARY KEY CHECK(id = 1),
                    version INTEGER NOT NULL,
                    percentage INTEGER NOT NULL
                        CHECK(percentage IN (10, 30, 50, 100))
                )
            """)


# Dagitima dahil edilen cihazlari belirle
def get_eligible_devices(percentage):

    if percentage not in ROLLOUT_STAGES:
        raise ValueError("Gecersiz dagitim orani.")

    count = len(DEVICE_IDS) * percentage // 100

    return list(DEVICE_IDS[:count])


# Veritabanindaki dagitim durumunu oku
def get_rollout(db_path):

    with closing(
        sqlite3.connect(db_path)
    ) as connection:

        row = connection.execute("""
            SELECT version, percentage
            FROM rollout_policy
            WHERE id = 1
        """).fetchone()

    if row is None:

        return {
            "active": False,
            "version": None,
            "percentage": 0,
            "eligible_devices": []
        }

    version, percentage = row

    return {
        "active": True,
        "version": version,
        "percentage": percentage,
        "eligible_devices": get_eligible_devices(
            percentage
        )
    }


# Dagitim oranini guvenli sekilde degistir
def configure_rollout(
        version,
        percentage,
        db_path):

    if type(version) is not int or version < 1:
        raise ValueError("Gecersiz surum.")

    if percentage not in ROLLOUT_STAGES:
        raise ValueError("Gecersiz dagitim orani.")

    with closing(
        sqlite3.connect(db_path)
    ) as connection:

        with connection:

            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute("""
                SELECT version, percentage
                FROM rollout_policy
                WHERE id = 1
            """).fetchone()

            # Ilk dagitim
            if row is None:

                if percentage != 10:
                    raise ValueError(
                        "Dagitim yuzde 10 ile baslamali."
                    )

            else:

                old_version, old_percentage = row

                # Ayni surumun dagitimi
                if version == old_version:

                    old_index = ROLLOUT_STAGES.index(
                        old_percentage
                    )

                    new_index = ROLLOUT_STAGES.index(
                        percentage
                    )

                    # Asama atlanamaz veya geriye gidilemez
                    if new_index not in (
                        old_index,
                        old_index + 1
                    ):

                        raise ValueError(
                            "Dagitim asamasi atlanamaz "
                            "veya geriye alinamaz."
                        )

                # Yeni surumun dagitimi
                else:

                    if (
                        version <= old_version
                        or old_percentage != 100
                        or percentage != 10
                    ):

                        raise ValueError(
                            "Yeni dagitim baslatilamaz."
                        )

            # Dagitim durumunu kaydet
            connection.execute("""
                INSERT INTO rollout_policy (
                    id, version, percentage
                )
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    version = excluded.version,
                    percentage = excluded.percentage
            """, (
                version,
                percentage
            ))

    return get_rollout(db_path)


# Cihazin dagitima dahil olup olmadigini kontrol et
def require_eligible_device(device_id, db_path):

    policy = get_rollout(db_path)

    if not policy["active"]:

        raise HTTPException(
            status_code=409,
            detail="Aktif dagitim bulunmuyor."
        )

    if device_id not in policy["eligible_devices"]:

        raise HTTPException(
            status_code=403,
            detail="Cihaz henuz dagitim grubuna dahil degil."
        )

    return policy


# Paket dosyasinin konumunu bul
def find_package(package_dir, version):

    package_path = (
        Path(package_dir)
        / f"model_update_v{version}.zip"
    )

    if (
        not package_path.is_file()
        or package_path.is_symlink()
    ):

        raise HTTPException(
            status_code=404,
            detail="Guncelleme paketi bulunamadi."
        )

    return package_path


# Rollout API adreslerini olustur
def create_rollout_router(package_dir, db_path):

    router = APIRouter(
        prefix="/rollout",
        tags=["Canary Deployment"]
    )

    # Dagitim durumunu goster
    @router.get("")
    def rollout_status():

        return get_rollout(db_path)

    # Dagitim oranini degistir
    @router.post("")
    def update_rollout(request: RolloutRequest):

        find_package(
            package_dir,
            request.version
        )

        try:

            return configure_rollout(
                request.version,
                request.percentage,
                db_path
            )

        except ValueError as error:

            raise HTTPException(
                status_code=409,
                detail=str(error)
            ) from error

    # Cihaza uygun guncelleme bilgisini gonder
    @router.get("/{device_id}/latest")
    def device_latest(device_id: str):

        policy = require_eligible_device(
            device_id,
            db_path
        )

        version = policy["version"]

        package_path = find_package(
            package_dir,
            version
        )

        return {
            "version": version,
            "package_name": package_path.name,
            "package_size": package_path.stat().st_size,
            "download_url": (
                f"/rollout/{device_id}/download/{version}"
            )
        }

    # Sadece izin verilen cihaza paketi gonder
    @router.get("/{device_id}/download/{version}")
    def device_download(
            device_id: str,
            version: int):

        policy = require_eligible_device(
            device_id,
            db_path
        )

        if version != policy["version"]:

            raise HTTPException(
                status_code=403,
                detail="Bu surum aktif dagitima ait degil."
            )

        package_path = find_package(
            package_dir,
            version
        )

        return FileResponse(
            path=package_path,
            filename=package_path.name,
            media_type="application/zip"
        )

    return router