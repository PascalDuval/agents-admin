"""Commande build : fiches -> morceaux -> embeddings (incrémental, reprise possible)."""

from __future__ import annotations

import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import psycopg

from agent_admin import llm
from agent_admin.index import store
from agent_admin.index.chunking import chunk_fiche, estimate_tokens
from agent_admin.index.models import Chunk

PRICE_PER_MILLION_TOKENS = 0.10  # dollars, mistral-embed
DEFAULT_BATCH = 32
# Garde-fou : on refuse de supprimer plus de la moitié des fiches en base d'un coup
# (fichier tronqué ou mauvais fichier passé en argument).
MAX_DELETION_RATIO = 0.5

EmbedFn = Callable[[Sequence[str]], list[list[float]]]
LogFn = Callable[[str], None]


class BuildError(RuntimeError):
    """Arrêt de la commande build (message destiné à l'utilisateur)."""


@dataclass
class ChangePlan:
    """Comparaison entre les morceaux calculés et ceux déjà en base."""

    created: list[Chunk] = field(default_factory=list)
    modified: list[Chunk] = field(default_factory=list)
    unchanged: list[Chunk] = field(default_factory=list)
    deleted_ids: list[str] = field(default_factory=list)


@dataclass
class BuildReport:
    """Bilan affiché à la fin de build."""

    fiches: int = 0
    created: int = 0
    modified: int = 0
    unchanged: int = 0
    deleted: int = 0
    fiches_deleted: int = 0
    embedded: int = 0
    tokens: int = 0

    @property
    def cost(self) -> float:
        return estimate_cost(self.tokens)


def estimate_cost(tokens: int) -> float:
    """Coût estimé en dollars (0,10 $ par million de tokens)."""
    return tokens / 1_000_000 * PRICE_PER_MILLION_TOKENS


def plan_changes(chunks: list[Chunk], existing: dict[str, str]) -> ChangePlan:
    """Classe les morceaux en créés / modifiés / inchangés, et liste les morceaux à supprimer."""
    plan = ChangePlan()
    for chunk in chunks:
        if chunk.id not in existing:
            plan.created.append(chunk)
        elif existing[chunk.id] != chunk.hash:
            plan.modified.append(chunk)
        else:
            plan.unchanged.append(chunk)
    current = {c.id for c in chunks}
    plan.deleted_ids = sorted(cid for cid in existing if cid not in current)
    return plan


def chunk_all(fiches: list[dict[str, Any]]) -> list[Chunk]:
    """Découpe toutes les fiches."""
    return [chunk for fiche in fiches for chunk in chunk_fiche(fiche)]


def summarize_chunks(chunks: list[Chunk]) -> list[tuple[str, int, int, int]]:
    """Par type : (type, nombre, taille moyenne en mots, taille max), du plus fréquent au moins fréquent."""
    by_type: dict[str, list[int]] = {}
    for chunk in chunks:
        by_type.setdefault(chunk.type, []).append(chunk.nb_mots)
    rows = [(t, len(v), round(statistics.mean(v)), max(v)) for t, v in by_type.items()]
    return sorted(rows, key=lambda r: -r[1])


def embed_pending(conn: psycopg.Connection, fiche_ids: list[str] | None, batch_size: int,
                  embed: EmbedFn, log: LogFn) -> tuple[int, int]:
    """Calcule les embeddings manquants, lot par lot ; renvoie (morceaux vectorisés, tokens estimés)."""
    pending = store.pending_chunks(conn, fiche_ids)
    done = tokens = 0
    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        vectors = embed([texte for _, texte in batch])
        if len(vectors) != len(batch):
            raise BuildError(f"L'API a renvoyé {len(vectors)} vecteurs pour {len(batch)} textes.")
        store.save_embeddings(conn, [(cid, vec) for (cid, _), vec in zip(batch, vectors)])
        done += len(batch)
        tokens += sum(estimate_tokens(texte) for _, texte in batch)
        if done % (batch_size * 20) == 0 or done == len(pending):
            log(f"  embeddings : {done}/{len(pending)}")
    return done, tokens


def run_build(conn: psycopg.Connection, fiches_path: Path, limit: int | None = None,
              batch_size: int = DEFAULT_BATCH, embed: EmbedFn = llm.embed_with_retry,
              log: LogFn = print) -> BuildReport:
    """Synchronise la base avec fiches.jsonl et calcule les embeddings manquants.

    Avec ``limit`` : seules les N premières fiches sont traitées, rien n'est supprimé
    en dehors d'elles. Sans ``limit`` : les fiches absentes du fichier sont supprimées.
    """
    fiches = list(store.read_fiches(fiches_path))
    if limit is not None:
        fiches = fiches[:limit]
    fiche_ids = [f["id"] for f in fiches]
    report = BuildReport(fiches=len(fiches))

    if limit is None:
        in_db = set(_fiche_ids_in_db(conn))
        missing = len(in_db - set(fiche_ids))
        if in_db and missing > len(in_db) * MAX_DELETION_RATIO:
            raise BuildError(
                f"Arrêt : {missing} fiches sur {len(in_db)} seraient supprimées de la base. "
                f"Vérifiez le fichier {fiches_path} (tronqué ?)."
            )
        report.fiches_deleted, report.deleted = store.delete_missing_fiches(conn, fiche_ids)

    store.upsert_fiches(conn, fiches)
    chunks = chunk_all(fiches)
    plan = plan_changes(chunks, store.existing_chunk_hashes(conn, fiche_ids))
    report.created, report.modified, report.unchanged = len(plan.created), len(plan.modified), len(plan.unchanged)
    report.deleted += store.delete_chunks(conn, plan.deleted_ids)
    store.upsert_chunks(conn, plan.created + plan.modified)
    log(f"{len(fiches)} fiches, {len(chunks)} morceaux : {report.created} créés, {report.modified} modifiés, "
        f"{report.unchanged} inchangés, {report.deleted} supprimés")

    report.embedded, report.tokens = embed_pending(conn, None if limit is None else fiche_ids,
                                                   batch_size, embed, log)
    return report


def _fiche_ids_in_db(conn: psycopg.Connection) -> list[str]:
    return [row[0] for row in conn.execute("SELECT id FROM fiches").fetchall()]
