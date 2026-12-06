"""Tests des citations vérifiées : chiffres présents dans la fiche citée (J12)."""

import pytest

from agent_admin.agent.verify import figures, known_figures, split_sentences, unverified_figures


@pytest.mark.parametrize("text, expected", [
    ("Le passeport coûte 86 €.", [("86", "€")]),
    ("Plafond de 1 200 euros par an.", [("1200", "€")]),
    ("Plafond de 1 200,50 €.", [("1200.50", "€")]),
    ("Réponse sous 10 jours.", [("10", "jour")]),
    ("L'hôpital déclare le décès sous 24 h.", [("24", "heure")]),
    ("Une réduction de 30 %.", [("30", "%")]),
    ("Au moins 60 ans.", [("60", "an")]),
    ("Faites la demande en mairie.", []),
    ("La 1re demande se fait en ligne.", []),
])
def test_figures_are_extracted_and_normalized(text, expected):
    assert [figure for figure, _ in figures(text)] == expected


def test_figure_present_in_fiche_is_verified():
    fiche = "Les services du département accusent réception du dossier dans un délai de 10 jours."
    assert unverified_figures("Le département répond sous 10 jours.", [fiche]) == []


def test_figure_absent_from_fiche_is_reported_as_written():
    fiche = "Les services du département accusent réception du dossier dans un délai de 10 jours."
    assert unverified_figures("Le département répond sous 15 jours.", [fiche]) == ["15 jours"]


def test_unit_matters():
    assert unverified_figures("Comptez 10 mois.", ["Délai de 10 jours."]) == ["10 mois"]


def test_fiche_may_put_words_between_number_and_unit():
    fiche = "à condition de ne pas avoir travaillé au cours des 3 derniers mois"
    assert unverified_figures("Elle ne doit pas avoir travaillé depuis 3 mois.", [fiche]) == []


def test_different_spacing_and_unit_spelling_match():
    assert unverified_figures("Plafond : 1200 €.", ["plafond de 1 200 euros"]) == []
    assert unverified_figures("Sous 24 heures.", ["dans les 24 h"]) == []


def test_question_figures_are_allowed_as_reference():
    question = "Mon père a 85 ans, quelles aides ?"
    assert unverified_figures("Votre père de 85 ans peut demander l'Apa.", ["Apa dès 60 ans.", question]) == []


def test_known_figures_union():
    assert known_figures(["86 €", "sous 10 jours"]) == {("86", "€"), ("10", "jour")}


def test_split_sentences():
    assert split_sentences("Oui. Vous y avez peut-être droit ! Faites la simulation ?") == [
        "Oui.", "Vous y avez peut-être droit !", "Faites la simulation ?"]
