"""Tests de l'affichage et de la ligne de commande de l'agent (réponse simulée, aucun appel réseau)."""

import json
from datetime import date

from agent_admin.agent import __main__ as cli
from agent_admin.agent.models import Answer, Lead, Sourced, SourceInfo
from agent_admin.agent.render import LICENCE, MENTION_IA, render_json, render_text


def full_answer() -> Answer:
    info = SourceInfo(fiche_id="F1", title="Carte d'identité", url="https://www.service-public.fr/F1",
                      date_maj=date(2025, 3, 7))
    other = SourceInfo(fiche_id="F2", title="Passeport", url="https://www.service-public.fr/F2",
                       date_maj=date(2024, 1, 2))
    return Answer(
        kind="reponse", short_answer="Faites une demande en mairie.", main_source="F1",
        urgence=None,
        steps=[Sourced("Prenez rendez-vous.", "F1"), Sourced("Déposez le dossier.", "F1")],
        documents=[Sourced("Une photo d'identité.", "F1")],
        cost=Sourced("Gratuit.", "F1"), delay=Sourced("Environ deux semaines.", "F1"),
        where=Sourced("la mairie", "F1"), leads=[Lead("Passeport", "Un passeport sert aussi.", "F2")],
        to_know=[Sourced("Le dossier peut varier.", "F1")],
        sources={"F1": info, "F2": other},
    )


def test_text_sections_follow_the_spec_order():
    text = render_text(full_answer())
    order = ["Faites une demande", "Étapes", "Pièces à fournir", "Coût", "Délai", "Où s'adresser",
             "Autres pistes", "À savoir", LICENCE]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)


def test_sources_come_from_database_info_with_date_and_licence():
    text = render_text(full_answer())
    assert "Source : Carte d'identité (https://www.service-public.fr/F1) — mise à jour le 07/03/2025" in text
    assert "Autre source : Passeport (https://www.service-public.fr/F2) — mise à jour le 02/01/2024" in text
    assert text.rstrip().endswith(MENTION_IA)


def test_urgence_comes_first():
    answer = full_answer()
    answer.urgence = "En cas d'urgence : 17 (police)."
    assert render_text(answer).startswith("En cas d'urgence : 17 (police).")


def test_orientation_has_no_sources_and_keeps_the_ai_mention():
    answer = Answer(kind="orientation", short_answer="", main_source="", orientation="Adressez-vous à la mairie.")
    text = render_text(answer)
    assert text.startswith("Adressez-vous à la mairie.")
    assert LICENCE not in text and MENTION_IA in text


def test_json_has_iso_dates_and_no_debug_block():
    answer = full_answer()
    answer.debug = {"contexte": "très long"}
    data = json.loads(render_json(answer))
    assert data["sources"]["F1"]["date_maj"] == "2025-03-07"
    assert "debug" not in data


def test_cli_text_json_and_aidant_flag(monkeypatch, capsys):
    seen = {}

    def fake_answer(question, aidant=False):
        seen.update(question=question, aidant=aidant)
        return full_answer()

    monkeypatch.setattr(cli, "answer_question", fake_answer)
    assert cli.main(["Ma carte expire ?", "--aidant"]) == 0
    out = capsys.readouterr().out
    assert "Faites une demande en mairie." in out and seen == {"question": "Ma carte expire ?", "aidant": True}
    assert cli.main(["Ma carte expire ?", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["main_source"] == "F1"


def test_cli_refuses_empty_question(capsys):
    assert cli.main(["   "]) == 1
    assert "vide" in capsys.readouterr().err


def test_cli_debug_prints_context(monkeypatch, capsys):
    answer = full_answer()
    answer.debug = {"contexte": "[F1] Carte — mise à jour le 07/03/2025", "fiches": [], "mots_contexte": 6,
                    "duree_recherche_s": 1.0, "duree_modele_s": 2.0, "appels_modele": 1, "tokens_entree": 9,
                    "tokens_sortie": 4, "cout_modele_dollars": 0.0}
    monkeypatch.setattr(cli, "answer_question", lambda question, aidant=False: answer)
    assert cli.main(["question", "--debug"]) == 0
    assert "contexte envoyé au modèle" in capsys.readouterr().out


def test_only_cited_fiches_appear_as_sources():
    answer = full_answer()
    answer.leads = []
    text = render_text(answer)
    assert "Passeport" not in text and "Carte d'identité" in text
