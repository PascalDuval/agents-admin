"""Ingestion du flux DILA : archive ZIP -> data/processed/{fiches.jsonl, ressources.json, rapport}.

Usage :
    uv run python -m agent_admin.ingestion                 # data/raw/fiches_particuliers.download
    uv run python -m agent_admin.ingestion --zip <chemin>  # autre archive
    uv run python -m agent_admin.ingestion --download      # télécharge d'abord la dernière archive
"""

import argparse
import collections
import dataclasses
import datetime as dt
import json
import re
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_admin.ingestion.download import download_archive
from agent_admin.ingestion.models import Fiche
from agent_admin.ingestion.parse import parse_fiche, parse_ressource

DEFAULT_ZIP = Path("data/raw/fiches_particuliers.download")
OUTPUT_DIR = Path("data/processed")

_ID = re.compile(r"^([A-Z])\d")
_DATE_IN_NAME = re.compile(r"(\d{4})(\d{2})(\d{2})")


@dataclass
class IngestionResult:
    """Résultat d'une ingestion, avant écriture sur disque."""

    fiches: list[Fiche] = field(default_factory=list)
    ressources: dict[str, dict[str, Any]] = field(default_factory=dict)
    gardees: collections.Counter[str] = field(default_factory=collections.Counter)
    exclues: collections.Counter[str] = field(default_factory=collections.Counter)
    erreurs: list[dict[str, str]] = field(default_factory=list)
    fichiers_lus: int = 0


def natural_key(identifier: str) -> tuple[str, int, str]:
    """Clé de tri naturel : F2 avant F10."""
    match = re.match(r"^([A-Z]+)(\d+)", identifier)
    return (match.group(1), int(match.group(2)), identifier) if match else (identifier, 0, identifier)


def archive_date(zip_path: Path, archive: zipfile.ZipFile) -> str | None:
    """Date de l'archive : celle du nom (AAAAMMJJ), sinon la plus récente des fichiers."""
    match = _DATE_IN_NAME.search(zip_path.name)
    if match:
        try:
            return dt.date(*map(int, match.groups())).isoformat()
        except ValueError:
            pass
    stamps = [info.date_time for info in archive.infolist()]
    return dt.date(*max(stamps)[:3]).isoformat() if stamps else None


def process_entry(name: str, data: bytes, result: IngestionResult) -> None:
    """Traite un fichier de l'archive ; une erreur est consignée, jamais propagée."""
    match = _ID.match(Path(name).name)
    prefix = match.group(1) if match else None
    try:
        if prefix == "F":
            fiche = parse_fiche(data, Path(name).name)
            if fiche is None:
                result.exclues["Fiche F de type exclu (recherche guidée…)"] += 1
            else:
                result.fiches.append(fiche)
                result.gardees[fiche.type] += 1
        elif prefix == "R":
            parsed = parse_ressource(data, Path(name).name)
            if parsed is None:
                result.exclues["Ressource R inattendue"] += 1
            else:
                result.ressources[parsed[0]] = parsed[1]
                result.exclues["Ressource R (lue pour ressources.json)"] += 1
        elif prefix == "N":
            result.exclues["Dossier ou thème N"] += 1
        else:
            result.exclues["Fichier d'index ou autre"] += 1
    except Exception as error:  # noqa: BLE001 - une fiche ne doit jamais tout arrêter
        result.erreurs.append({"fichier": name, "erreur": f"{type(error).__name__}: {error}"})


def ingest_zip(zip_path: Path) -> IngestionResult:
    """Lit toutes les fiches directement dans l'archive, sans la décompresser."""
    result = IngestionResult()
    with zipfile.ZipFile(zip_path) as archive:
        date = archive_date(zip_path, archive)
        for info in sorted(archive.infolist(), key=lambda i: i.filename):
            if info.is_dir() or not info.filename.lower().endswith(".xml"):
                continue
            result.fichiers_lus += 1
            process_entry(info.filename, archive.read(info), result)
    result.fiches = [
        dataclasses.replace(f, source=dataclasses.replace(f.source, archive=zip_path.name, date_archive=date))
        for f in sorted(result.fiches, key=lambda f: natural_key(f.id))
    ]
    result.ressources = dict(sorted(result.ressources.items(), key=lambda kv: natural_key(kv[0])))
    return result


def build_report(zip_path: Path, result: IngestionResult) -> dict[str, Any]:
    """Rapport d'ingestion (source, comptes, erreurs)."""
    date_archive = result.fiches[0].source.date_archive if result.fiches else None
    return {
        "date_ingestion": dt.datetime.now().isoformat(timespec="seconds"),
        "source": {"fichier": zip_path.name, "date_archive": date_archive,
                   "mention": "Service-Public.gouv.fr / DILA"},
        "fichiers_lus": result.fichiers_lus,
        "fiches_ecrites": len(result.fiches),
        "fiches_par_type": dict(result.gardees.most_common()),
        "exclusions": dict(result.exclues.most_common()),
        "ressources": len(result.ressources),
        "nb_erreurs": len(result.erreurs),
        "erreurs": result.erreurs,
    }


def write_outputs(result: IngestionResult, report: dict[str, Any], out_dir: Path) -> None:
    """Écrit fiches.jsonl, ressources.json et rapport_ingestion.json en UTF-8."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "fiches.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        for fiche in result.fiches:
            out.write(json.dumps(fiche.to_dict(), ensure_ascii=False) + "\n")
    for name, payload in (("ressources.json", result.ressources), ("rapport_ingestion.json", report)):
        (out_dir / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def print_summary(report: dict[str, Any], out_dir: Path) -> None:
    """Affiche le résumé de fin de traitement."""
    print(f"Archive : {report['source']['fichier']} (du {report['source']['date_archive']})")
    print(f"Fichiers lus : {report['fichiers_lus']}")
    print(f"Fiches écrites : {report['fiches_ecrites']}")
    for fiche_type, count in report["fiches_par_type"].items():
        print(f"  - {fiche_type} : {count}")
    print(f"Exclusions : {sum(report['exclusions'].values())}")
    for reason, count in report["exclusions"].items():
        print(f"  - {reason} : {count}")
    print(f"Erreurs : {report['nb_erreurs']}")
    for error in report["erreurs"][:10]:
        print(f"  - {error['fichier']} : {error['erreur']}")
    print(f"Sorties dans {out_dir}/")


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée en ligne de commande."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Ingestion des fiches Service-Public (flux DILA v3.5).")
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP, help="archive ZIP du flux")
    parser.add_argument("--download", action="store_true", help="télécharger d'abord la dernière archive")
    parser.add_argument("--out", type=Path, default=OUTPUT_DIR, help="dossier de sortie")
    args = parser.parse_args(argv)

    zip_path: Path = args.zip
    if args.download:
        print("Téléchargement de la dernière archive…")
        zip_path = download_archive()
        print(f"Archive enregistrée : {zip_path}")
    if not zip_path.is_file():
        print(f"Archive introuvable : {zip_path}", file=sys.stderr)
        return 1
    if not zipfile.is_zipfile(zip_path):
        print(f"Ce fichier n'est pas une archive ZIP : {zip_path}", file=sys.stderr)
        return 1

    result = ingest_zip(zip_path)
    report = build_report(zip_path, result)
    write_outputs(result, report, args.out)
    print_summary(report, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
