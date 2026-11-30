"""Tests de l'orchestration : lecture du ZIP, rapport, sorties, téléchargement."""

import datetime as dt
import json
import zipfile
from pathlib import Path

import pytest

from agent_admin.ingestion.__main__ import build_report, ingest_zip, main, natural_key
from agent_admin.ingestion.download import dated_filename, download_archive

from .conftest import FIXTURES


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    """Archive ZIP de test construite à partir des fixtures, plus un index et un dossier N."""
    path = tmp_path / "fiches_particuliers_20261130.zip"
    with zipfile.ZipFile(path, "w") as zf:
        for xml in sorted(FIXTURES.glob("*.xml")):
            zf.write(xml, xml.name)
        zf.writestr("menu.xml", "<Menu/>")
        zf.writestr("N358.xml", '<Publication ID="N358" type="Dossier"/>')
    return path


def test_ingest_zip_keeps_excludes_and_logs_errors(archive: Path) -> None:
    result = ingest_zip(archive)
    assert [f.id for f in result.fiches] == ["F1225", "F1341", "F11601"]  # tri naturel
    assert result.fichiers_lus == 8
    assert result.gardees["Fiche d'information conditionnée"] == 2
    assert result.gardees["Fiche Question-réponse conditionnée"] == 1
    assert sum(result.exclues.values()) == 4  # recherche guidée, R, N, index
    assert list(result.ressources) == ["R45668"]
    assert len(result.erreurs) == 1
    assert result.erreurs[0]["fichier"] == "F99999_casse.xml"
    assert "ParseError" in result.erreurs[0]["erreur"]


def test_source_carries_archive_name_and_date(archive: Path) -> None:
    fiche = ingest_zip(archive).fiches[0]
    assert fiche.source.archive == "fiches_particuliers_20261130.zip"
    assert fiche.source.date_archive == "2026-11-30"


def test_report_contents(archive: Path) -> None:
    report = build_report(archive, ingest_zip(archive))
    assert report["source"]["fichier"] == archive.name
    assert report["source"]["date_archive"] == "2026-11-30"
    assert report["fiches_ecrites"] == 3
    assert report["nb_erreurs"] == 1


def test_main_writes_utf8_outputs(archive: Path, tmp_path: Path) -> None:
    out = tmp_path / "processed"
    assert main(["--zip", str(archive), "--out", str(out)]) == 0
    lines = (out / "fiches.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    first = json.loads(lines[0])
    assert first["id"] == "F1225"
    assert "Impôt" in lines[0]  # accents écrits tels quels (ensure_ascii=False)
    ressources = json.loads((out / "ressources.json").read_text(encoding="utf-8"))
    assert ressources["R45668"]["type"] == "Téléservice"
    rapport = json.loads((out / "rapport_ingestion.json").read_text(encoding="utf-8"))
    assert rapport["nb_erreurs"] == 1


def test_main_missing_archive(tmp_path: Path) -> None:
    assert main(["--zip", str(tmp_path / "absent.zip"), "--out", str(tmp_path)]) == 1


def test_natural_key_orders_numbers() -> None:
    assert sorted(["F10", "F2", "F1"], key=natural_key) == ["F1", "F2", "F10"]


def test_dated_filename() -> None:
    assert dated_filename(dt.date(2026, 11, 30)) == "fiches_particuliers_20261130.zip"


def test_download_archive_from_local_url(archive: Path, tmp_path: Path) -> None:
    dest = tmp_path / "raw"
    path = download_archive(dest, url=archive.as_uri(), day=dt.date(2026, 12, 1))
    assert path == dest / "fiches_particuliers_20261201.zip"
    assert zipfile.is_zipfile(path)


def test_download_rejects_non_zip(tmp_path: Path) -> None:
    fake = tmp_path / "page.html"
    fake.write_text("<html></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="ZIP"):
        download_archive(tmp_path / "raw", url=fake.as_uri(), day=dt.date(2026, 12, 1))
    assert not list((tmp_path / "raw").iterdir())
