"""Accès à la base : schéma, fiches, morceaux et embeddings."""

import json
from collections.abc import Iterable, Iterator
from itertools import islice
from pathlib import Path
from typing import Any

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_FICHES = Path("data/processed/fiches.jsonl")
BATCH_SIZE = 500

FICHE_COLUMNS: tuple[str, ...] = (
    "id", "titre", "type", "url", "date_maj", "theme", "description", "source_archive", "date_archive",
    "pivots_locaux", "pivots_aide",
)

UPSERT_FICHE_SQL: str = (
    f"INSERT INTO fiches ({', '.join(FICHE_COLUMNS)}) "
    f"VALUES ({', '.join(['%s'] * len(FICHE_COLUMNS))}) "
    "ON CONFLICT (id) DO UPDATE SET "
    + ", ".join(f"{col} = EXCLUDED.{col}" for col in FICHE_COLUMNS if col != "id")
)


def init_schema(conn: psycopg.Connection) -> None:
    """Applique schema.sql (idempotent : relançable sans erreur)."""
    conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
    register_vector(conn)


def fiche_row(data: dict[str, Any]) -> tuple[Any, ...]:
    """Convertit une ligne de fiches.jsonl en valeurs pour la table fiches."""
    theme = data.get("theme") or {}
    source = data.get("source") or {}
    return (
        data["id"],
        data["titre"],
        data["type"],
        data["url"],
        data["date_maj"],
        theme.get("titre"),
        data.get("description") or None,
        source.get("archive"),
        source.get("date_archive"),
        list(data.get("pivots_locaux") or []),
        list(data.get("pivots_aide") or []),
    )


def fiche_stats(conn: psycopg.Connection) -> tuple[list[tuple[str, int]], int, str | None]:
    """Renvoie (nombre de fiches par type, total, version de l'extension vector)."""
    by_type = conn.execute("SELECT type, count(*) FROM fiches GROUP BY type ORDER BY 2 DESC, 1").fetchall()
    total = conn.execute("SELECT count(*) FROM fiches").fetchone()[0]
    row = conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()
    return by_type, total, row[0] if row else None


def read_fiches(path: Path) -> Iterator[dict[str, Any]]:
    """Lit fiches.jsonl ligne par ligne."""
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def batched(items: Iterable[Any], size: int) -> Iterator[list[Any]]:
    """Découpe un itérable en lots de taille ``size``."""
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch


def load_fiches(conn: psycopg.Connection, path: Path = DEFAULT_FICHES, batch_size: int = BATCH_SIZE) -> int:
    """Insère ou met à jour les fiches par id, par lots ; renvoie le nombre de fiches traitées."""
    total = 0
    with conn.cursor() as cur:
        for batch in batched((fiche_row(f) for f in read_fiches(path)), batch_size):
            cur.executemany(UPSERT_FICHE_SQL, batch)
            conn.commit()
            total += len(batch)
    return total


def upsert_fiches(conn: psycopg.Connection, fiches: Iterable[dict[str, Any]], batch_size: int = BATCH_SIZE) -> int:
    """Insère ou met à jour une liste de fiches (dictionnaires de fiches.jsonl)."""
    total = 0
    with conn.cursor() as cur:
        for batch in batched((fiche_row(f) for f in fiches), batch_size):
            cur.executemany(UPSERT_FICHE_SQL, batch)
            total += len(batch)
    conn.commit()
    return total


# --- Morceaux -------------------------------------------------------------------------

CHUNK_COLUMNS: tuple[str, ...] = (
    "id", "fiche_id", "ordre", "type", "chemin", "texte", "nb_mots", "services", "refs", "hash",
)

# Si le texte (donc le hash) change, l'embedding est effacé pour être recalculé.
UPSERT_CHUNK_SQL: str = (
    f"INSERT INTO chunks ({', '.join(CHUNK_COLUMNS)}) "
    f"VALUES ({', '.join(['%s'] * len(CHUNK_COLUMNS))}) "
    "ON CONFLICT (id) DO UPDATE SET "
    + ", ".join(f"{col} = EXCLUDED.{col}" for col in CHUNK_COLUMNS if col != "id")
    + ", embedding = CASE WHEN chunks.hash = EXCLUDED.hash THEN chunks.embedding ELSE NULL END"
)


def chunk_row(chunk: Any) -> tuple[Any, ...]:
    """Convertit un Chunk en valeurs pour la table chunks."""
    return (
        chunk.id, chunk.fiche_id, chunk.ordre, chunk.type, chunk.chemin, chunk.texte, chunk.nb_mots,
        Jsonb(chunk.services), Jsonb(chunk.references), chunk.hash,
    )


def existing_chunk_hashes(conn: psycopg.Connection, fiche_ids: list[str] | None = None) -> dict[str, str]:
    """Hash des morceaux déjà en base (tous, ou ceux des fiches indiquées)."""
    if fiche_ids is None:
        rows = conn.execute("SELECT id, hash FROM chunks").fetchall()
    else:
        rows = conn.execute("SELECT id, hash FROM chunks WHERE fiche_id = ANY(%s)", (fiche_ids,)).fetchall()
    return dict(rows)


def upsert_chunks(conn: psycopg.Connection, chunks: list[Any], batch_size: int = BATCH_SIZE) -> None:
    """Insère ou met à jour des morceaux (sans embedding)."""
    with conn.cursor() as cur:
        for batch in batched((chunk_row(c) for c in chunks), batch_size):
            cur.executemany(UPSERT_CHUNK_SQL, batch)
            conn.commit()


def delete_chunks(conn: psycopg.Connection, chunk_ids: list[str]) -> int:
    """Supprime des morceaux par identifiant ; renvoie le nombre supprimé."""
    if not chunk_ids:
        return 0
    deleted = conn.execute("DELETE FROM chunks WHERE id = ANY(%s)", (chunk_ids,)).rowcount
    conn.commit()
    return deleted


def delete_missing_fiches(conn: psycopg.Connection, keep_ids: list[str]) -> tuple[int, int]:
    """Supprime les fiches absentes de ``keep_ids`` (et leurs morceaux, par cascade).

    Renvoie (fiches supprimées, morceaux supprimés).
    """
    chunks = conn.execute(
        "SELECT count(*) FROM chunks WHERE NOT (fiche_id = ANY(%s))", (keep_ids,)
    ).fetchone()[0]
    fiches = conn.execute("DELETE FROM fiches WHERE NOT (id = ANY(%s))", (keep_ids,)).rowcount
    conn.commit()
    return fiches, chunks


def count_fiches(conn: psycopg.Connection) -> int:
    """Nombre de fiches en base."""
    return conn.execute("SELECT count(*) FROM fiches").fetchone()[0]


def pending_chunks(conn: psycopg.Connection, fiche_ids: list[str] | None = None) -> list[tuple[str, str]]:
    """Morceaux sans embedding : liste de (id, texte), dans l'ordre des identifiants."""
    sql = "SELECT id, texte FROM chunks WHERE embedding IS NULL"
    if fiche_ids is None:
        return conn.execute(sql + " ORDER BY id").fetchall()
    return conn.execute(sql + " AND fiche_id = ANY(%s) ORDER BY id", (fiche_ids,)).fetchall()


def save_embeddings(conn: psycopg.Connection, pairs: list[tuple[str, list[float]]]) -> None:
    """Enregistre les embeddings d'un lot et valide (permet la reprise après interruption)."""
    with conn.cursor() as cur:
        cur.executemany(
            "UPDATE chunks SET embedding = %s WHERE id = %s",
            [(Vector(vector), chunk_id) for chunk_id, vector in pairs],
        )
    conn.commit()


def size_stats(conn: psycopg.Connection) -> dict[str, float]:
    """Taille en Mo de la base, et des tables fiches et chunks (index et TOAST compris)."""
    row = conn.execute(
        "SELECT pg_database_size(current_database()), pg_total_relation_size('fiches'), "
        "pg_total_relation_size('chunks'), pg_indexes_size('chunks')"
    ).fetchone()
    mb = 1024 * 1024
    return {"base": row[0] / mb, "fiches": row[1] / mb, "chunks": row[2] / mb, "chunks_index": row[3] / mb}


def chunk_stats(conn: psycopg.Connection) -> dict[str, Any]:
    """Statistiques des morceaux : par type, sans embedding, fiches sans résumé."""
    by_type = conn.execute(
        "SELECT type, count(*), round(avg(nb_mots)), max(nb_mots) FROM chunks GROUP BY type ORDER BY 2 DESC"
    ).fetchall()
    total, avg_words = conn.execute("SELECT count(*), round(avg(nb_mots)) FROM chunks").fetchone()
    without_embedding = conn.execute("SELECT count(*) FROM chunks WHERE embedding IS NULL").fetchone()[0]
    without_resume = conn.execute(
        "SELECT count(*) FROM fiches f WHERE NOT EXISTS "
        "(SELECT 1 FROM chunks c WHERE c.fiche_id = f.id AND c.type = 'resume')"
    ).fetchone()[0]
    return {
        "by_type": [(t, n, int(a or 0), m) for t, n, a, m in by_type],
        "total": total,
        "avg_words": int(avg_words or 0),
        "without_embedding": without_embedding,
        "fiches_without_resume": without_resume,
    }
