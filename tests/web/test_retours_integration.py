"""Test d'intégration : un retour enregistré puis relu dans la vraie table ``retours`` (J20).

Ignoré si DATABASE_URL est absente. Lancer seul : ``uv run pytest -m integration``. La ligne de test porte la
version de prompt ``ZTEST`` et est supprimée à la fin.
"""

import os
from datetime import date

import pytest

from agent_admin import db
from agent_admin.web.retours import NeonRetourStore, Retour, fetch

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("DATABASE_URL", "").strip() in {"", "a_remplir"},
        reason="DATABASE_URL absente",
    ),
]


def test_neon_store_saves_a_cleaned_report_without_personal_columns():
    retour = Retour(jour=date(2026, 12, 8), type="signalement", utile=None, categorie="pas_clair",
                    commentaire="appelez-moi au [numéro]", fiche="F21246", kind="reponse", aidant=False,
                    historique=False, prompt_version="ZTEST", commit="test")
    try:
        NeonRetourStore().save(retour)
        with db.connect(with_vector=False) as conn:
            saved = [r for r in fetch(conn, date(2026, 12, 8)) if r.prompt_version == "ZTEST"]
            columns = {row[0] for row in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'retours'").fetchall()}
        assert saved == [retour]
        assert not columns & {"question", "reponse", "ip", "session", "commune", "heure"}
    finally:
        with db.connect(with_vector=False) as conn:
            conn.execute("DELETE FROM retours WHERE prompt_version = 'ZTEST'")
            conn.commit()
