"""Téléchargement de la dernière archive du flux (data.gouv.fr)."""

import datetime as dt
import shutil
import ssl
import urllib.request
import zipfile
from pathlib import Path

import truststore

DOWNLOAD_URL = "https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac"
RAW_DIR = Path("data/raw")
TIMEOUT_SECONDS = 120


def dated_filename(day: dt.date) -> str:
    """Nom de fichier daté : fiches_particuliers_AAAAMMJJ.zip."""
    return f"fiches_particuliers_{day:%Y%m%d}.zip"


def download_archive(
    dest_dir: Path = RAW_DIR, url: str = DOWNLOAD_URL, day: dt.date | None = None
) -> Path:
    """Télécharge l'archive, vérifie que c'est un ZIP et renvoie son chemin."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / dated_filename(day or dt.date.today())
    partial = target.with_suffix(".part")
    request = urllib.request.Request(url, headers={"User-Agent": "agent-admin-ingestion"})
    # Certificats du système (magasin Windows) : nécessaire derrière un antivirus qui inspecte le TLS (J21).
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    with (urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=context) as response,
          partial.open("wb") as out):
        shutil.copyfileobj(response, out)
    if not zipfile.is_zipfile(partial):
        partial.unlink()
        raise ValueError(f"Le fichier téléchargé depuis {url} n'est pas une archive ZIP.")
    partial.replace(target)
    return target
