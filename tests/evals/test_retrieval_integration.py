"""Test d'intégration : évaluation de Q001 sur la vraie base (1 appel Mistral Small + 1 embedding).

Ignoré si DATABASE_URL est absente. Lancer seul : ``uv run pytest -m integration``.
"""

import json
import os

import pytest

from agent_admin.evals.__main__ import main

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("DATABASE_URL", "").strip() in {"", "a_remplir"},
        reason="DATABASE_URL absente",
    ),
]


def test_retrieval_q001(tmp_path, request):
    # Appel payant : ne tourne qu'avec « -m integration », jamais dans un « uv run pytest » simple.
    if "integration" not in (request.config.getoption("markexpr") or ""):
        pytest.skip("appelle l'API Mistral : lancer avec -m integration")
    assert main(["retrieval", "--ids", "Q001", "--out", str(tmp_path), "--label", "test intégration"]) == 0
    run = json.loads(next(tmp_path.glob("*_retrieval.json")).read_text(encoding="utf-8"))
    result = run["resultats"][0]
    assert result["id"] == "Q001"
    assert result["erreur"] is None
    assert len(result["obtenues"]) == 5
