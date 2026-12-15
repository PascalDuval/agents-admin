"""État de la mise à jour quotidienne dans Neon (J25) : une table ``maj_etat`` d'une seule ligne.

La mise à jour tourne sur le PC de Pascal ; l'appli en ligne (Koyeb) n'a pas le fichier ``data/maj/etat.json``.
``maj`` écrit donc son dernier passage dans Neon, et ``/api/health?complet=1`` le lit (repli sur le fichier en
local). Aucune donnée personnelle : date, statut, date de l'archive.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS maj_etat (
    id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    passage timestamp NOT NULL,
    statut text NOT NULL,
    date_archive text
)
"""


def save_state(conn: Any, passage: datetime, statut: str, date_archive: str | None) -> None:
    """Remplace l'unique ligne (table créée si besoin)."""
    conn.execute(SCHEMA)
    conn.execute("INSERT INTO maj_etat (id, passage, statut, date_archive) VALUES (1, %s, %s, %s) "
                 "ON CONFLICT (id) DO UPDATE SET passage = EXCLUDED.passage, statut = EXCLUDED.statut, "
                 "date_archive = EXCLUDED.date_archive", (passage, statut, date_archive or None))
    conn.commit()


def read_state(conn: Any) -> dict[str, Any] | None:
    """Dernier passage au format de ``etat.json`` (``{"date": ISO, "statut": …}``), ou None (pas de table, vide)."""
    exists = conn.execute("SELECT to_regclass('maj_etat') IS NOT NULL").fetchone()[0]
    if not exists:
        return None
    row = conn.execute("SELECT passage, statut, date_archive FROM maj_etat WHERE id = 1").fetchone()
    if row is None:
        return None
    passage, statut, date_archive = row
    return {"date": passage.isoformat(timespec="seconds"), "statut": statut, "date_archive": date_archive}
