"""Création du schéma et chargement de la table fiches."""

import json
from collections.abc import Iterable, Iterator
from itertools import islice
from pathlib import Path
from typing import Any

import psycopg
from pgvector.psycopg import register_vector

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_FICHES = Path("data/processed/fiches.jsonl")
BATCH_SIZE = 500

FICHE_COLUMNS: tuple[str, ...] = (
    "id", "titre", "type", "url", "date_maj", "theme", "description", "source_archive", "date_archive",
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
