from collections import Counter


# Takip edilecek 10 Canary cihazi
DEVICE_IDS = tuple(
    f"Canary-{i:02d}"
    for i in range(1, 11)
)


STATUS_LABELS = {
    "success": "Basarili",
    "no_update": "Zaten guncel",
    "downloaded": "Indirildi",
    "rejected": "Reddedildi",
    "failed": "Basarisiz",
    "not_reported": "Rapor yok"
}


# Canary cihazlarini filtrele
def get_canary_devices(devices):

    return [
        device
        for device in devices
        if device["device_id"] in DEVICE_IDS
    ]


# 10 cihazin tamamini tabloda goster
def build_fleet_rows(devices, rollout):

    reports = {
        device["device_id"]: device
        for device in get_canary_devices(devices)
    }

    eligible_devices = set(
        rollout.get("eligible_devices", [])
    )

    rows = []

    for device_id in DEVICE_IDS:

        report = reports.get(device_id)

        if report is None:

            row = {
                "device_id": device_id,
                "current_version": None,
                "target_version": None,
                "status": "not_reported",
                "message": "Henuz rapor gonderilmedi.",
                "timestamp": None
            }

        else:

            row = dict(report)

        row["eligible"] = (
            device_id in eligible_devices
        )

        rows.append(row)

    return rows


# Genel Canary istatistiklerini hesapla
def fleet_summary(devices, rollout):

    rows = build_fleet_rows(
        devices,
        rollout
    )

    target_version = (
        rollout.get("version")
        if rollout.get("active")
        else None
    )

    reported = sum(
        row["status"] != "not_reported"
        for row in rows
    )

    updated = sum(
        target_version is not None
        and row["current_version"] == target_version
        for row in rows
    )

    healthy = sum(
        target_version is not None
        and row["current_version"] == target_version
        and row["status"] in (
            "success",
            "no_update"
        )
        for row in rows
    )

    rejected = sum(
        row["status"] == "rejected"
        for row in rows
    )

    failed = sum(
        row["status"] == "failed"
        for row in rows
    )

    eligible_count = sum(
        row["eligible"]
        for row in rows
    )

    progress = (
        updated / len(DEVICE_IDS) * 100
    )

    return {
        "total_devices": len(DEVICE_IDS),
        "reported_devices": reported,
        "updated_devices": updated,
        "healthy_devices": healthy,
        "rejected_devices": rejected,
        "failed_devices": failed,
        "eligible_devices": eligible_count,
        "target_version": target_version,
        "progress": progress
    }


# Islem durumlarinin dagilimini hesapla
def status_distribution(rows):

    return dict(Counter(
        row["status"]
        for row in rows
    ))


# Model surumlerinin dagilimini hesapla
def version_distribution(rows):

    versions = []

    for row in rows:

        version = row.get(
            "current_version"
        )

        if version is None:

            versions.append("Bilinmiyor")

        else:

            versions.append(
                f"v{version}"
            )

    return dict(Counter(versions))


# Guncelleme gecmisini filtrele
def filter_history(
        history,
        device_id=None,
        status=None,
        canary_only=False):

    result = []

    for row in history:

        if (
            canary_only
            and row["device_id"] not in DEVICE_IDS
        ):
            continue

        if (
            device_id is not None
            and row["device_id"] != device_id
        ):
            continue

        if (
            status is not None
            and row["status"] != status
        ):
            continue

        result.append(row)

    return result