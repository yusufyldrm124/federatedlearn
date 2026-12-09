import requests


SERVER_URL = "http://127.0.0.1:8000"

TIMEOUT = (5, 15)


# API baglanti hatasi
class DashboardAPIError(RuntimeError):
    pass


# Sunucudan JSON verisi al
def get_json(endpoint, server_url=SERVER_URL):

    url = (
        server_url.rstrip("/")
        + endpoint
    )

    try:

        response = requests.get(
            url,
            timeout=TIMEOUT,
            allow_redirects=False
        )

        response.raise_for_status()

        if response.status_code != 200:
            raise ValueError(
                "Beklenmeyen HTTP durum kodu."
            )

        data = response.json()

        if not isinstance(data, dict):
            raise ValueError(
                "Gecersiz JSON yapisi."
            )

        return data

    except (
        requests.RequestException,
        ValueError
    ) as error:

        raise DashboardAPIError(
            f"{endpoint}: {error}"
        ) from error


# Panel icin gerekli tum verileri al
def load_dashboard(server_url=SERVER_URL):

    server = get_json(
        "/", server_url
    )

    versions = get_json(
        "/versions", server_url
    )

    rollout = get_json(
        "/rollout", server_url
    )

    devices = get_json(
        "/devices", server_url
    )

    history = get_json(
        "/history?limit=500", server_url
    )

    # API yanitlarinin temel yapisini kontrol et
    if server.get("status") != "online":
        raise DashboardAPIError(
            "Sunucu aktif degil."
        )

    if not isinstance(
        versions.get("versions"), list
    ):
        raise DashboardAPIError(
            "Gecersiz surum listesi."
        )

    if not isinstance(
        rollout.get("active"), bool
    ):
        raise DashboardAPIError(
            "Gecersiz rollout durumu."
        )

    if not isinstance(
        devices.get("devices"), list
    ):
        raise DashboardAPIError(
            "Gecersiz cihaz listesi."
        )

    if not isinstance(
        history.get("history"), list
    ):
        raise DashboardAPIError(
            "Gecersiz gecmis listesi."
        )

    # Cihaz ve gecmis kayitlarini kontrol et
    for rows in (
        devices["devices"],
        history["history"]
    ):

        for row in rows:

            if (
                not isinstance(row, dict)
                or not isinstance(
                    row.get("device_id"), str
                )
                or type(
                    row.get("current_version")
                ) is not int
                or not isinstance(
                    row.get("status"), str
                )
            ):
                raise DashboardAPIError(
                    "Gecersiz cihaz raporu."
                )

    return {
        "server": server,
        "versions": versions["versions"],
        "rollout": rollout,
        "devices": devices["devices"],
        "history": history["history"]
    }