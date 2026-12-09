import re

from pathlib import Path
from typing import Literal
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from pydantic import BaseModel, Field

from server.database import (
    initialize_database,
    save_update_log,
    get_update_history,
    get_devices,
    DB_PATH
)

from server.rollout import (
    initialize_rollout,
    get_rollout,
    create_rollout_router
)


BASE_DIR = Path(__file__).resolve().parent.parent

PACKAGE_DIR = BASE_DIR / "packages"


# Istemciden gelecek rapor
class UpdateReport(BaseModel):

    device_id: str = Field(
        min_length=1,
        max_length=100
    )

    current_version: int = Field(ge=0)

    target_version: int | None = Field(
        default=None,
        ge=1
    )

    status: Literal[
        "success",
        "failed",
        "rejected",
        "no_update",
        "downloaded"
    ]

    message: str = Field(
        default="",
        max_length=1000
    )


# Mevcut ZIP paketlerini bul
def get_available_versions(package_dir=PACKAGE_DIR):

    versions = []

    package_dir = Path(package_dir)

    for file in package_dir.glob(
            "model_update_v*.zip"):

        if not file.is_file() or file.is_symlink():
            continue

        match = re.fullmatch(
            r"model_update_v([1-9][0-9]*)\.zip",
            file.name
        )

        if match:
            versions.append(int(match.group(1)))

    return sorted(versions)


# FastAPI uygulamasini olustur
def create_app(
        package_dir=PACKAGE_DIR,
        db_path=DB_PATH):

    package_dir = Path(package_dir)

    # Sunucu baslangic islemleri
    @asynccontextmanager
    async def lifespan(app):

        initialize_database(db_path)

        # Yeni rollout tablosu
        initialize_rollout(db_path)

        package_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        print("OTA sunucusu baslatildi.")

        yield

        print("OTA sunucusu kapatildi.")


    app = FastAPI(
        title="Secure Federated OTA API",
        description=(
            "Imzali ONNX paketleri ve "
            "kademeli dagitim sunucusu"
        ),
        version="1.1.0",
        lifespan=lifespan
    )

    # Yeni rollout API'lerini ekle
    app.include_router(
        create_rollout_router(
            package_dir,
            db_path
        )
    )

    # Aktif rollout varsa eski indirme yolunu kapat
    def check_legacy_access():

        policy = get_rollout(db_path)

        if policy["active"]:

            raise HTTPException(
                status_code=403,
                detail=(
                    "Kademeli dagitim aktif. "
                    "Cihaza ozel rollout API kullanilmali."
                )
            )

    # 1. Sunucu durumunu goster
    @app.get("/")
    def home():

        return {
            "service": "Secure Federated OTA",
            "status": "online",
            "api_version": "1.1.0"
        }

    # 2. Mevcut surumleri listele
    @app.get("/versions")
    def list_versions():

        versions = get_available_versions(
            package_dir
        )

        return {
            "versions": versions,
            "total": len(versions)
        }

    # 3. En yeni surumu getir
    @app.get("/latest")
    def latest_version():

        check_legacy_access()

        versions = get_available_versions(
            package_dir
        )

        if not versions:

            raise HTTPException(
                status_code=404,
                detail="Guncelleme paketi bulunamadi."
            )

        latest = versions[-1]

        package_path = (
            package_dir
            / f"model_update_v{latest}.zip"
        )

        return {
            "version": latest,
            "package_name": package_path.name,
            "package_size": package_path.stat().st_size,
            "download_url": f"/download/{latest}"
        }

    # 4. Normal paket indirme
    @app.get("/download/{version}")
    def download_package(version: int):

        check_legacy_access()

        if version < 1:

            raise HTTPException(
                status_code=400,
                detail="Gecersiz surum numarasi."
            )

        package_path = (
            package_dir
            / f"model_update_v{version}.zip"
        )

        if (
            not package_path.is_file()
            or package_path.is_symlink()
        ):

            raise HTTPException(
                status_code=404,
                detail="Istenen paket bulunamadi."
            )

        return FileResponse(
            path=package_path,
            filename=package_path.name,
            media_type="application/zip"
        )

    # 5. Istemci raporu al
    @app.post("/report")
    def receive_report(report: UpdateReport):

        log_id = save_update_log(
            device_id=report.device_id,
            current_version=report.current_version,
            target_version=report.target_version,
            status=report.status,
            message=report.message,
            db_path=db_path
        )

        return {
            "success": True,
            "log_id": log_id,
            "message": "Rapor kaydedildi."
        }

    # 6. Cihazlari listele
    @app.get("/devices")
    def list_devices():

        devices = get_devices(db_path)

        return {
            "total": len(devices),
            "devices": devices
        }

    # 7. Guncelleme gecmisini listele
    @app.get("/history")
    def update_history(
            limit: int = Query(
                default=100,
                ge=1,
                le=500
            )):

        history = get_update_history(
            limit=limit,
            db_path=db_path
        )

        return {
            "total": len(history),
            "history": history
        }

    return app


app = create_app()