"""Publication des sorties binaires sans écrasement par défaut."""

import errno
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

_NO_HARD_LINK = {errno.ENOSYS, errno.ENOTSUP, errno.EPERM, errno.EMLINK}


def _publish_new(staged: Path, destination: Path, data: bytes) -> None:
    # Sous Windows, rename échoue si la destination existe.
    if os.name == "nt":
        staged.rename(destination)
        return

    try:
        os.link(staged, destination)
    except OSError as error:
        if error.errno not in _NO_HARD_LINK:
            raise
        # Certains systèmes de fichiers ne permettent pas les liens durs.
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)


def write_file(destination: Path, data: bytes, *, force: bool) -> None:
    """Prépare puis publie la sortie dans son dossier de destination."""
    stream = NamedTemporaryFile(
        mode="wb", dir=destination.parent, prefix=".endec-", delete=False
    )
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(data)

        if force:
            staged.replace(destination)
        else:
            _publish_new(staged, destination, data)
    except FileExistsError as error:
        raise FileExistsError(
            f"la sortie {str(destination)!r} existe déjà. "
            "Utilisez --force pour la remplacer."
        ) from error
    finally:
        staged.unlink(missing_ok=True)
