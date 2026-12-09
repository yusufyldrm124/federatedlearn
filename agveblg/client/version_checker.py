# Anti-Rollback hatasi
class RollbackError(ValueError):
    pass


# Model surumlerini kontrol et
def check_new_version(
        current_version,
        new_version):

    if (
        type(current_version) is not int
        or current_version < 1
    ):
        raise ValueError("Gecersiz mevcut surum.")

    if (
        type(new_version) is not int
        or new_version < 1
    ):
        raise ValueError("Gecersiz yeni surum.")

    # Eski surumlerin kurulmasini engelle
    if new_version < current_version:

        raise RollbackError(
            f"Anti-Rollback: v{new_version} surumu "
            f"v{current_version} surumunden eski."
        )

    # Ayni surumun tekrar kurulmasini engelle
    if new_version == current_version:

        raise RollbackError(
            "Ayni surum tekrar kurulamaz."
        )

    return True