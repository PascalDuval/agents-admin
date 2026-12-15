"""Déroulé d'une mise à jour (spec J21, § 2) ; la base, Mistral et le réseau passent par ``Services``.

Principe : jamais de base cassée. Tant que l'archive n'a pas passé les contrôles et que le coût n'est pas sous le
plafond, rien n'est écrit en base. Si la mise à jour de la base échoue en cours de route, l'état n'enregistre pas
l'archive : le passage suivant la reprend (``index build`` est incrémental et reprend les embeddings manquants).
"""

from __future__ import annotations

import hashlib
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from agent_admin.evals.dataset import Question, load_questions
from agent_admin.index.build import BuildError
from agent_admin.index.store import read_fiches
from agent_admin.ingestion.__main__ import build_report, ingest_zip, write_outputs
from agent_admin.maj import changes as changes_mod
from agent_admin.maj import quality
from agent_admin.maj.report import (MajResult, append_history, load_json, render_markdown, save_json)

ARCHIVE_PATTERN = re.compile(r"^fiches_particuliers_\d{8}\.zip$")
ARCHIVES_KEPT = 3


@dataclass
class Paths:
    """Emplacements (tous sous ``data/``, ignoré par Git)."""

    raw_dir: Path = Path("data/raw")
    processed_dir: Path = Path("data/processed")
    maj_dir: Path = Path("data/maj")
    questions: Path = Path("evals/questions.jsonl")

    @property
    def work_dir(self) -> Path:
        return self.maj_dir / "travail"

    @property
    def etat(self) -> Path:
        return self.maj_dir / "etat.json"

    @property
    def reference(self) -> Path:
        return self.maj_dir / "reference.json"

    @property
    def history(self) -> Path:
        return self.maj_dir / "historique.csv"

    @property
    def reports_dir(self) -> Path:
        return self.maj_dir / "rapports"


@dataclass
class Options:
    zip_path: Path | None = None
    dry_run: bool = False
    force: bool = False
    e2e: bool = False
    sans_eval: bool = False
    plafond: float = 0.30


@dataclass
class Services:
    """Accès extérieurs (réseau, base, Mistral) ; les tests passent des fonctions simulées."""

    download: Callable[[Path], Path]
    estimate: Callable[[Path], dict[str, Any]]  # fiches.jsonl -> {"tokens", "cost", "created", "modified", ...}
    build: Callable[[Path], dict[str, Any]]  # fiches.jsonl -> bilan (created, modified, deleted, embedded, cost)
    retrieval: Callable[[Path], dict[str, Any]]  # dossier des rapports -> {"top5" (%), "questions", "cost", "rapport"}
    e2e: Callable[[Path], dict[str, Any]]  # dossier des rapports -> résumé de l'évaluation (+ "rapport")
    sizes: Callable[[], dict[str, float]]  # tailles en Mo : base, fiches, chunks, retours
    today: Callable[[], date] = date.today
    log: Callable[[str], None] = print
    questions: Callable[[Path], list[Question]] = field(default=load_questions)
    # J24 : supprime les retours des usagers de plus de 12 mois (jour -> lignes supprimées) ; None = pas de purge
    purge_retours: Callable[[date], int] | None = None
    # J25 : écrit le dernier passage dans Neon (table maj_etat, lue par l'appli en ligne) ; None = rien
    save_etat: Callable[[datetime, str, str | None], None] | None = None


class Stop(Exception):
    """Arrêt volontaire d'un passage (alerte déjà notée dans le résultat)."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_error(error: Exception) -> str:
    """Message d'erreur sans chaîne de connexion (le mot de passe ne doit jamais sortir)."""
    text = str(error)
    if "postgres" in text.lower() or "password" in text.lower():
        return type(error).__name__
    return f"{type(error).__name__} : {text[:200]}" if text else type(error).__name__


def install_outputs(source: Path, target: Path) -> None:
    """Copie les fichiers de ``source`` dans ``target`` ; les anciens sont gardés dans ``target.prec``.

    Fichier par fichier, sans supprimer ni renommer de dossier : sous OneDrive, Windows refuse parfois de supprimer
    un dossier qu'il est en train de synchroniser (« Accès refusé », J21).
    """
    previous = target.with_name(target.name + ".prec")
    target.mkdir(parents=True, exist_ok=True)
    previous.mkdir(parents=True, exist_ok=True)
    for path in sorted(p for p in source.iterdir() if p.is_file()):
        old = target / path.name
        if old.exists():
            shutil.copy2(old, previous / path.name)
        partial = target / (path.name + ".part")
        shutil.copy2(path, partial)
        partial.replace(old)


def prune_archives(raw_dir: Path, keep: int = ARCHIVES_KEPT, protect: Path | None = None) -> list[str]:
    """Garde les ``keep`` archives datées les plus récentes de ``data/raw/`` ; renvoie les noms supprimés."""
    archives = sorted((p for p in raw_dir.glob("fiches_particuliers_*.zip") if ARCHIVE_PATTERN.match(p.name)),
                      key=lambda p: p.name, reverse=True)
    removed = []
    for path in archives[keep:]:
        if protect is not None and path.resolve() == protect.resolve():
            continue
        path.unlink()
        removed.append(path.name)
    return removed


def _parse_day(text: str | None) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None


def run(paths: Paths, options: Options, services: Services) -> MajResult:
    """Un passage complet ; ne lève jamais d'exception (erreur notée dans le résultat)."""
    result = MajResult(jour=services.today(), dry_run=options.dry_run)
    etat = load_json(paths.etat)
    try:
        _run(paths, options, services, result, etat)
    except Stop:
        pass
    except BuildError as error:  # garde-fou de suppression : alerte, pas erreur technique
        result.alertes.append(f"Mise à jour de la base arrêtée : {error}")
    except Exception as error:  # noqa: BLE001 - tout est noté dans le rapport, le passage suivant reprendra
        result.erreur = safe_error(error)
    if not options.dry_run:
        _purge_retours(services, result)
    _finish(paths, options, services, result, etat)
    return result


def _run(paths: Paths, options: Options, services: Services, result: MajResult, etat: dict[str, Any]) -> None:
    log = services.log
    # 1. Archive
    downloaded = options.zip_path is None
    if downloaded:
        log("Téléchargement de la dernière archive (data.gouv.fr)…")
        zip_path = services.download(paths.raw_dir)
    else:
        zip_path = options.zip_path
    result.archive, result.sha256 = zip_path.name, sha256(zip_path)
    last = etat.get("archive") or {}
    if last.get("sha256") == result.sha256 and not options.force:
        result.rien_de_nouveau = True
        result.archive, result.date_archive = last.get("nom", result.archive), last.get("date_archive", "")
        if downloaded and zip_path.name != last.get("nom"):
            zip_path.unlink()  # copie identique à l'archive déjà traitée
        if options.e2e:  # contrôle hebdomadaire : utile même sans nouvelle archive (dimanche, pas de publication)
            _e2e(paths, services, result)
            _sizes(services, result)
        raise Stop

    # 2. Ingestion dans un dossier de travail + contrôles
    log(f"Lecture de l'archive {zip_path.name}…")
    ingestion = ingest_zip(zip_path)
    report = build_report(zip_path, ingestion)
    write_outputs(ingestion, report, paths.work_dir)  # fichiers écrasés en place (dossier jamais supprimé)
    result.fiches = len(ingestion.fiches)
    result.date_archive = report["source"]["date_archive"] or ""
    previous_file = paths.processed_dir / "fiches.jsonl"
    previous = list(read_fiches(previous_file)) if previous_file.is_file() else []
    result.fiches_veille = len(previous)
    problems = changes_mod.ingestion_problems(report, len(previous))
    if problems:
        result.alertes += problems
        raise Stop

    # 3. Différences et effets sur le jeu de test (jamais modifié automatiquement)
    current = [fiche.to_dict() for fiche in ingestion.fiches]
    redirections = changes_mod.read_redirections(zip_path)
    result.changes = changes_mod.build_changes(previous, current, redirections, _parse_day(result.date_archive))
    alerts, infos = changes_mod.dataset_findings(services.questions(paths.questions), {f["id"] for f in current},
                                                 result.changes, redirections)
    result.alertes += alerts
    result.infos += infos
    log(f"{result.fiches} fiches : {len(result.changes.nouvelles)} nouvelles, {len(result.changes.modifiees)} "
        f"modifiées, {len(result.changes.disparues)} disparues.")

    # 4. Coût estimé, plafond
    fiches_file = paths.work_dir / "fiches.jsonl"
    estimate = services.estimate(fiches_file)
    result.cout_estime = float(estimate["cost"])
    log(f"Coût estimé des embeddings : {result.cout_estime:.4f} $ (plafond {options.plafond:.2f} $).")
    if result.cout_estime > options.plafond and not options.force:
        result.alertes.append(f"Coût estimé {result.cout_estime:.2f} $ au-dessus du plafond de "
                              f"{options.plafond:.2f} $ : rien n'a été dépensé. Relancer à la main avec --force "
                              "si c'est attendu (grosse mise à jour de janvier).")
        raise Stop
    if options.dry_run:
        result.tailles = services.sizes()
        raise Stop

    # 5. Base : fiches puis morceaux et embeddings (incrémental, garde-fou de suppression)
    log("Mise à jour de la base (fiches, morceaux, embeddings)…")
    build = services.build(fiches_file)
    result.build = {key: int(build.get(key, 0)) for key in ("created", "modified", "deleted", "embedded")}
    result.cout_reel += float(build.get("cost", 0.0))
    install_outputs(paths.work_dir, paths.processed_dir)
    etat["archive"] = {"nom": result.archive, "sha256": result.sha256, "date_archive": result.date_archive,
                       "traitee_le": datetime.now().isoformat(timespec="seconds")}
    save_json(paths.etat, etat)  # la base correspond désormais à cette archive

    # 6. Recherche (cache de reformulation : mesure comparable)
    if not options.sans_eval:
        log("Contrôle de la recherche sur le jeu de test…")
        measure = services.retrieval(paths.reports_dir)
        top5 = float(measure["top5"])
        result.top5, result.cout_reel = top5, result.cout_reel + float(measure.get("cost", 0.0))
        if measure.get("rapport"):
            result.rapports.append(str(measure["rapport"]))
        questions = int(measure.get("questions", 0))
        reference = load_json(paths.reference)
        mismatch = quality.reference_mismatch(questions, reference.get("questions")) if "top5" in reference else None
        if mismatch:  # J22 : jamais de comparaison entre deux jeux de test différents
            result.alertes.append(mismatch)
        elif "top5" in reference:
            result.top5_reference = float(reference["top5"])
            alert = quality.retrieval_alert(top5, result.top5_reference)
            if alert:
                result.alertes.append(alert)
        else:
            save_reference(paths.reference, top5, questions, result.jour, result.archive)
            result.top5_reference, result.reference_creee = top5, True

    # 7. Bout en bout (une fois par semaine)
    if options.e2e:
        _e2e(paths, services, result)

    # 8. Taille de la base ; 9. ménage
    _sizes(services, result)
    result.archives_supprimees = prune_archives(paths.raw_dir, protect=zip_path)


def save_reference(path: Path, top5: float, questions: int, day: date, archive: str) -> dict[str, Any]:
    """Référence de la recherche : score top 5 et nombre de questions du jeu de test mesuré (J22)."""
    reference = {"top5": top5, "questions": questions, "date": day.isoformat(), "archive": archive}
    save_json(path, reference)
    return reference


def new_reference(paths: Paths, services: Services) -> dict[str, Any]:
    """Recrée la référence après un changement du jeu de test, sans toucher à la base (J22).

    L'ancienne référence est gardée dans ``reference.prec.json`` (fichier écrasé en place, jamais de dossier
    supprimé : OneDrive).
    """
    services.log("Mesure de la recherche sur le jeu de test (nouvelle référence)…")
    measure = services.retrieval(paths.reports_dir)
    previous = load_json(paths.reference)
    if previous:
        save_json(paths.maj_dir / "reference.prec.json", previous)
    archive = (load_json(paths.etat).get("archive") or {}).get("nom", "")
    reference = save_reference(paths.reference, float(measure["top5"]), int(measure.get("questions", 0)),
                               services.today(), archive)
    return {**reference, "precedente": previous, "cost": float(measure.get("cost", 0.0)),
            "rapport": measure.get("rapport")}


def _e2e(paths: Paths, services: Services, result: MajResult) -> None:
    """Évaluation de bout en bout : alerte sous E2E_MIN (88 %) ou si le hors périmètre n'est pas complet."""
    services.log("Évaluation de bout en bout (jeu de test complet, ≈ 1 $ pour 200 questions)…")
    summary = services.e2e(paths.reports_dir)
    result.e2e = float(summary.get("score_e2e", 0.0))
    result.hors_perimetre = f"{summary.get('orientation_succes_auto', 0)}/{summary.get('orientation_n', 0)}"
    result.cout_reel += float(summary.get("cout_total_dollars", 0.0))
    if summary.get("rapport"):
        result.rapports.append(str(summary["rapport"]))
    result.alertes += quality.e2e_alerts(summary)


def _purge_retours(services: Services, result: MajResult) -> None:
    """J24 : retours de plus de 12 mois supprimés chaque jour, même sans nouvelle archive ; un échec avertit."""
    if services.purge_retours is None:
        return
    try:
        removed = services.purge_retours(result.jour)
    except Exception as error:  # noqa: BLE001 - la purge ne doit pas faire échouer la mise à jour
        result.avertissements.append(f"Purge des retours de plus de 12 mois impossible : {safe_error(error)}")
        return
    if removed:
        result.infos.append(f"Retours de plus de 12 mois supprimés : {removed}.")


def _sizes(services: Services, result: MajResult) -> None:
    """Taille de la base : avertissement à 700 Mo, alerte à 850 Mo."""
    result.tailles = services.sizes()
    level, message = quality.size_level(result.tailles.get("base", 0.0))
    if message:
        (result.alertes if level == "alerte" else result.avertissements).append(message)


def report_file(directory: Path, day: date, dry_run: bool) -> Path:
    """``AAAA-MM-JJ.md`` (``-essai`` pour un essai) ; ``-2``, ``-3``… si le jour a déjà un rapport (jamais écrasé)."""
    stem = day.isoformat() + ("-essai" if dry_run else "")
    path, number = directory / f"{stem}.md", 1
    while path.exists():
        number += 1
        path = directory / f"{stem}-{number}.md"
    return path


def _finish(paths: Paths, options: Options, services: Services, result: MajResult, etat: dict[str, Any]) -> None:
    """Rapport du jour (sauf « rien de nouveau »), historique, dernier passage (sauf essai)."""
    paths.maj_dir.mkdir(parents=True, exist_ok=True)
    passage = datetime.now().replace(microsecond=0)
    if not options.dry_run:
        _save_etat_neon(services, result, passage, load_json(paths.etat) or etat)
    if not result.rien_de_nouveau or result.e2e is not None:
        report_path = report_file(paths.maj_dir, result.jour, options.dry_run)
        report_path.write_text(render_markdown(result), encoding="utf-8")
        result.rapports.insert(0, str(report_path))
    append_history(paths.history, result)
    if not options.dry_run:
        etat = load_json(paths.etat) or etat  # relu : l'archive a pu être enregistrée pendant le passage
        etat["dernier_passage"] = {"date": passage.isoformat(timespec="seconds"), "statut": result.statut}
        save_json(paths.etat, etat)


def _save_etat_neon(services: Services, result: MajResult, passage: datetime, etat: dict[str, Any]) -> None:
    """J25 : statut du passage dans Neon pour ``/api/health`` en ligne ; un échec n'est qu'un avertissement."""
    if services.save_etat is None:
        return
    date_archive = result.date_archive or (etat.get("archive") or {}).get("date_archive")
    try:
        services.save_etat(passage, result.statut, date_archive)
    except Exception as error:  # noqa: BLE001 - la base des fiches est déjà à jour, seul l'affichage manquerait
        result.avertissements.append(f"État de la mise à jour non écrit dans Neon : {safe_error(error)}")
