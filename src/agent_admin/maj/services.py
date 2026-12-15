"""Services réels de la mise à jour : téléchargement, base Neon, Mistral (non appelés par les tests unitaires)."""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from functools import partial
from pathlib import Path
from typing import Any

from agent_admin import db
from agent_admin.index import build as build_mod
from agent_admin.index import store
from agent_admin.index.chunking import estimate_tokens
from agent_admin.ingestion.download import download_archive
from agent_admin.maj import etat as etat_mod
from agent_admin.maj.pipeline import Services

REFORMULATION_CACHE = Path("data/cache/reformulations.json")
QUESTIONS = Path("evals/questions.jsonl")
FICHES = Path("data/processed/fiches.jsonl")
MB = 1024 * 1024


def estimate(fiches_path: Path) -> dict[str, Any]:
    """Morceaux à créer, modifier, supprimer et coût des embeddings, en lisant la base sans l'écrire."""
    fiches = list(store.read_fiches(fiches_path))
    chunks = build_mod.chunk_all(fiches)
    with db.connect() as conn:
        plan = build_mod.plan_changes(chunks, store.existing_chunk_hashes(conn))
        pending_texts = conn.execute("SELECT texte FROM chunks WHERE embedding IS NULL").fetchall()
    tokens = sum(estimate_tokens(c.texte) for c in plan.created + plan.modified)
    tokens += sum(estimate_tokens(texte) for (texte,) in pending_texts)  # reprise d'un passage interrompu
    return {"tokens": tokens, "cost": build_mod.estimate_cost(tokens), "created": len(plan.created),
            "modified": len(plan.modified), "deleted": len(plan.deleted_ids), "pending": len(pending_texts)}


def build(fiches_path: Path) -> dict[str, Any]:
    """``index build`` incrémental (fiches disparues supprimées, garde-fou conservé)."""
    with db.connect() as conn:
        report = build_mod.run_build(conn, fiches_path)
    return {"created": report.created, "modified": report.modified, "deleted": report.deleted,
            "embedded": report.embedded, "cost": report.cost}


def retrieval(reports_dir: Path) -> dict[str, Any]:
    """``evals retrieval`` avec le cache de reformulation (≈ 0,01 $ sur 125 questions) ; rapport dans
    ``data/maj/rapports/``."""
    from agent_admin.evals.dataset import load_fiche_titles, load_questions
    from agent_admin.evals.reformulation_cache import ReformulationCache
    from agent_admin.evals.report import build_run, git_commit, write_run
    from agent_admin.evals.retrieval import run_retrieval
    from agent_admin.index.reformulate import reformulate
    from agent_admin.index.search import SearchOptions, search

    options = SearchOptions()
    cache = ReformulationCache(REFORMULATION_CACHE)
    search_fn = partial(search, options=options, reformulate_fn=cache.wrap(reformulate))
    results = run_retrieval(load_questions(QUESTIONS), search_fn=search_fn, k=5)
    cache.save()
    run = build_run(results, k=5, label="maj", commit=git_commit(), titles=load_fiche_titles(FICHES),
                    options=asdict(options), cache_stats={"hits": cache.hits, "misses": cache.misses})
    _, md_path = write_run(run, reports_dir)
    return {"top5": run["metriques"]["global"]["top5_attendue"], "questions": len(results),
            "cost": run["meta"]["cout_estime_dollars"], "rapport": str(md_path)}


def e2e(reports_dir: Path) -> dict[str, Any]:
    """``evals e2e --no-cache`` (≈ 0,60 $ sur 125 questions) ; rapport dans ``data/maj/rapports/``."""
    from agent_admin.agent.answer import answer_question
    from agent_admin.evals.dataset import load_questions
    from agent_admin.evals.e2e import build_e2e_run, run_e2e, write_e2e

    rows = run_e2e(load_questions(QUESTIONS), answer_question)
    run = build_e2e_run(rows, label="maj", repetitions=1, cache=False)
    _, md_path = write_e2e(run, reports_dir)
    return {**run["resume"], "rapport": str(md_path)}


def sizes() -> dict[str, float]:
    """Taille de la base et des tables ``fiches``, ``chunks`` et ``retours`` (Mo)."""
    with db.connect(with_vector=False) as conn:
        result = store.size_stats(conn)
        row = conn.execute("SELECT CASE WHEN to_regclass('retours') IS NULL THEN 0 "
                           "ELSE pg_total_relation_size('retours') END").fetchone()
    return {**result, "retours": row[0] / MB}


def halfvec_estimate() -> dict[str, float]:
    """Gain estimé d'un passage à ``halfvec(1024)`` (sans migrer) : vecteurs et index HNSW divisés par deux."""
    with db.connect(with_vector=False) as conn:
        vectors, index = conn.execute(
            "SELECT coalesce(sum(pg_column_size(embedding)), 0), "
            "coalesce(pg_relation_size(to_regclass('chunks_emb_idx')), 0) FROM chunks").fetchone()
        base = conn.execute("SELECT pg_database_size(current_database())").fetchone()[0]
    gain = (vectors + index) / 2
    return {"base": base / MB, "vecteurs": vectors / MB, "index_hnsw": index / MB, "gain": gain / MB,
            "apres": (base - gain) / MB}


def purge_retours(today: date) -> int:
    """Supprime de Neon les retours des usagers de plus de 12 mois (J24)."""
    from agent_admin.web.retours import purge_old

    with db.connect(with_vector=False) as conn:
        return purge_old(conn, today)


def save_etat(passage: datetime, statut: str, date_archive: str | None) -> None:
    """Écrit le dernier passage dans Neon (table ``maj_etat``, J25), lu par l'appli en ligne."""
    with db.connect(with_vector=False) as conn:
        etat_mod.save_state(conn, passage, statut, date_archive)


def real_services() -> Services:
    return Services(download=download_archive, estimate=estimate, build=build, retrieval=retrieval, e2e=e2e,
                    sizes=sizes, purge_retours=purge_retours, save_etat=save_etat)
