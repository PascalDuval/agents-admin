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


def _fiche_with_body(identifier: str, chapter_text: str) -> dict:
    fiche = _fiche(identifier, f"Fiche {identifier}")
    fiche["corps"] = [{"type": "texte", "titre": None, "texte": "", "condition": None, "enfants": [
        {"type": "chapitre", "titre": "Chapitre unique", "texte": chapter_text, "condition": None, "enfants": []},
    ]}]
    return fiche


def test_build_limit_then_incremental(tmp_path: Path, monkeypatch) -> None:
    from agent_admin import llm
    from agent_admin.index.build import run_build

    calls: list[int] = []

    def fake_embed(texts):
        calls.append(len(texts))
        return [[0.01] * 1024 for _ in texts]

    monkeypatch.setattr(llm, "embed", fake_embed)
    text = " ".join(f"mot{i}" for i in range(80))
    fiches = [_fiche_with_body(f"ZTEST{i}", text) for i in range(3)]
    path = tmp_path / "fiches.jsonl"
    _write(path, fiches)

    assert main(["init"]) == 0
    try:
        with db.connect() as conn:
            first = run_build(conn, path, limit=3, batch_size=4, log=lambda _: None)
            assert first.fiches == 3 and first.created == 6 and first.embedded == 6
            assert calls == [4, 2]  # par lots de 4

            second = run_build(conn, path, limit=3, log=lambda _: None)
            assert second.unchanged == 6 and second.embedded == 0  # rien à revectoriser

            fiches[0]["corps"][0]["enfants"][0]["texte"] = text + " ajout"
            _write(path, fiches)
            third = run_build(conn, path, limit=3, log=lambda _: None)
            assert third.modified == 1 and third.embedded == 1

            missing = conn.execute(
                "SELECT count(*) FROM chunks WHERE fiche_id LIKE 'ZTEST%' AND embedding IS NULL"
            ).fetchone()[0]
            assert missing == 0
        assert main(["build", "--fichier", str(path), "--limit", "3"]) == 0  # la CLI aussi
    finally:
        with db.connect() as conn:
            conn.execute("DELETE FROM fiches WHERE id LIKE 'ZTEST%'")  # morceaux supprimés par cascade


def test_build_then_search_returns_results(tmp_path: Path, monkeypatch) -> None:
    from agent_admin import llm
    from agent_admin.index.build import run_build
    from agent_admin.index.reformulate import Reformulation
    from agent_admin.index.search import SearchOptions, search

    query_vector = [0.0] * 1024
    query_vector[7] = 1.0  # vecteur propre aux fiches de test : elles sont les plus proches

    monkeypatch.setattr(llm, "embed", lambda texts: [list(query_vector) for _ in texts])
    text = "zorglubtest " + " ".join(f"mot{i}" for i in range(80))
    fiches = [_fiche_with_body(f"ZTEST{i}", text) for i in range(5)]
    path = tmp_path / "fiches.jsonl"
    _write(path, fiches)

    assert main(["init"]) == 0
    try:
        with db.connect() as conn:
            run_build(conn, path, limit=5, log=lambda _: None)
        reformulation, results = search(
            "question test", k=5,
            reformulate_fn=lambda q: Reformulation(q, "zorglubtest", False), options=SearchOptions(rerank=False),
        )
        assert results, "la recherche doit renvoyer des fiches"
        assert len(results) <= 5
        assert all(r.fiche_id.startswith("ZTEST") for r in results)
        assert all(1 <= len(r.extraits) <= 3 for r in results)
    finally:
        with db.connect() as conn:
            conn.execute("DELETE FROM fiches WHERE id LIKE 'ZTEST%'")
