"""Tests de la sérialisation JSON des fiches."""

import json

from agent_admin.ingestion.models import Fiche
from agent_admin.ingestion.parse import parse_fiche


def test_json_round_trip_without_loss(xml_bytes) -> None:
    for name in ("F1341.xml", "F1225.xml", "F11601.xml"):
        fiche = parse_fiche(xml_bytes(name), name)
        assert fiche is not None
        line = json.dumps(fiche.to_dict(), ensure_ascii=False)
        restored = Fiche.from_dict(json.loads(line))
        assert restored == fiche
        assert restored.to_dict() == fiche.to_dict()


def test_serialized_keys_follow_the_spec(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    data = fiche.to_dict()
    assert set(data) == {
        "id", "type", "titre", "url", "date_maj", "date_modif_importante", "description",
        "theme", "fil_ariane", "avertissements", "services_en_ligne", "references",
        "liens_internes", "corps", "source", "pivots_locaux", "pivots_aide",
    }
    assert set(data["corps"][0]) == {"type", "titre", "texte", "condition", "enfants"}
    assert set(data["source"]) == {"fichier", "archive", "date_archive"}
