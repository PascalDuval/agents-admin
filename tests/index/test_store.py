"""Tests unitaires (sans base) : connexion, conversion des fiches, découpage en lots."""

import pytest

from agent_admin import db
from agent_admin.config import ConfigError
from agent_admin.index.store import FICHE_COLUMNS, batched, fiche_row


@pytest.mark.parametrize("value", [None, "", "a_remplir"])
def test_missing_database_url_raises_clear_error(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", value)
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        db.get_database_url()


def test_masked_url_hides_credentials():
    masked = db.masked_url("postgresql://user:secret@ep-x.eu-central-1.aws.neon.tech/neondb?sslmode=require")
    assert "secret" not in masked and "user" not in masked
    assert masked == "postgresql://***@ep-x.eu-central-1.aws.neon.tech/neondb"


def test_fiche_row_maps_all_columns():
    data = {
        "id": "F1", "type": "Fiche d'information", "titre": "Titre", "url": "https://x/F1",
        "date_maj": "2026-04-15", "description": "Desc",
        "theme": {"id": "N1", "titre": "Argent"},
        "source": {"fichier": "F1.xml", "archive": "a.zip", "date_archive": "2026-11-30"},
        "pivots_locaux": ["caf", "msa"], "pivots_aide": ["france_services"],
    }
    row = fiche_row(data)
    assert len(row) == len(FICHE_COLUMNS)
    assert dict(zip(FICHE_COLUMNS, row)) == {
        "id": "F1", "titre": "Titre", "type": "Fiche d'information", "url": "https://x/F1",
        "date_maj": "2026-04-15", "theme": "Argent", "description": "Desc",
        "source_archive": "a.zip", "date_archive": "2026-11-30",
        "pivots_locaux": ["caf", "msa"], "pivots_aide": ["france_services"],
    }


def test_fiche_row_optional_fields_become_null():
    data = {"id": "F2", "type": "t", "titre": "T", "url": "u", "date_maj": "2026-01-01",
            "description": "", "theme": None, "source": {"fichier": "F2.xml"}}
    assert fiche_row(data)[5:] == (None, None, None, None, [], [])


def test_batched():
    assert list(batched(range(5), 2)) == [[0, 1], [2, 3], [4]]
    assert list(batched([], 3)) == []
