"""Test d'intégration : schéma et chargement des fiches dans une vraie base.

Ignoré si DATABASE_URL est absente. Lancer seul : ``uv run pytest -m integration``.
"""

import json
import os
from pathlib import Path

import pytest

from agent_admin import db
from agent_admin.index.__main__ import main

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("DATABASE_URL", "").strip() in {"", "a_remplir"},
        reason="DATABASE_URL absente",
    ),
]


def _fiche(identifier: str, titre: str) -> dict:
    return {
        "id": identifier, "type": "Fiche d'information", "titre": titre,
        "url": f"https://exemple.test/{identifier}", "date_maj": "2026-01-01",
        "source": {"fichier": f"{identifier}.xml", "archive": "test.zip", "date_archive": "2026-01-02"},
        "theme": {"id": "N1", "titre": "Thème test"}, "description": "Description",
    }


def _write(path: Path, fiches: list[dict]) -> None:
    path.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in fiches), encoding="utf-8")


def test_init_twice_then_load_all_fiches(tmp_path: Path) -> None:
    fiches = [_fiche(f"ZTEST{i}", f"Fiche test {i}") for i in range(7)]
    path = tmp_path / "fiches.jsonl"
    _write(path, fiches)

    assert main(["init"]) == 0
    assert main(["init"]) == 0
    try:
        assert main(["load-fiches", "--fichier", str(path)]) == 0
        fiches[0]["titre"] = "Titre modifié"
        _write(path, fiches)
        assert main(["load-fiches", "--fichier", str(path)]) == 0  # mise à jour, pas de doublon

        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id, titre, theme, source_archive, date_archive::text "
                "FROM fiches WHERE id LIKE 'ZTEST%' ORDER BY id"
            ).fetchall()
        assert [r[0] for r in rows] == [f["id"] for f in fiches]
        assert rows[0] == ("ZTEST0", "Titre modifié", "Thème test", "test.zip", "2026-01-02")
    finally:
        with db.connect() as conn:
            conn.execute("DELETE FROM fiches WHERE id LIKE 'ZTEST%'")
