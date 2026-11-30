"""Tests du rendu et de la normalisation du texte."""

import xml.etree.ElementTree as ET

from agent_admin.ingestion.text import normalize, render_element, title_of


def test_normalize_replaces_non_breaking_spaces() -> None:
    assert normalize("Carte d'identité : majeur") == "Carte d'identité : majeur"


def test_normalize_collapses_spaces_and_strips() -> None:
    assert normalize("\n  En   France \t\n") == "En France"
    assert normalize(None) == ""


def test_title_with_leading_newline_is_cleaned() -> None:
    element = ET.fromstring("<Situation><Titre>\nEn France</Titre></Situation>")
    assert title_of(element) == "En France"


def test_paragraph_keeps_visible_link_text_without_url() -> None:
    element = ET.fromstring(
        '<Paragraphe>Voir l\'<LienInterne LienPublication="R50821" type="Sigle">ANTS</LienInterne>'
        ' et <LienExterne URL="https://exemple.fr">ce site</LienExterne>.</Paragraphe>'
    )
    assert render_element(element) == ["Voir l'ANTS et ce site."]


def test_list_rendered_with_dashes() -> None:
    element = ET.fromstring(
        '<Liste type="puce">'
        "<Item><Paragraphe>Justificatif de domicile</Paragraphe></Item>"
        "<Item><Paragraphe>Photo</Paragraphe>"
        '<Liste type="puce"><Item><Paragraphe>de moins de 6 mois</Paragraphe></Item></Liste>'
        "</Item></Liste>"
    )
    assert render_element(element) == ["- Justificatif de domicile", "- Photo", "  - de moins de 6 mois"]


def test_table_rendered_as_markdown() -> None:
    element = ET.fromstring(
        "<Tableau><TitreRiche><Paragraphe>Plafonds</Paragraphe></TitreRiche>"
        '<Colonne largeur="50" type="normal"/><Colonne largeur="50" type="normal"/>'
        '<Rangée type="header"><Cellule><Paragraphe>Personnes</Paragraphe></Cellule>'
        "<Cellule><Paragraphe>Montant</Paragraphe></Cellule></Rangée>"
        '<Rangée type="normal"><Cellule><Paragraphe>2 personnes</Paragraphe></Cellule>'
        "<Cellule><Paragraphe><Valeur>52 303 €</Valeur></Paragraphe></Cellule></Rangée>"
        '<Rangée type="normal"><Cellule><Paragraphe>A | B</Paragraphe></Cellule></Rangée>'
        "</Tableau>"
    )
    assert render_element(element) == [
        "Plafonds",
        "| Personnes | Montant |",
        "| --- | --- |",
        "| 2 personnes | 52 303 € |",
        "| A \\| B |  |",
    ]


def test_conditioned_fragment_keeps_its_text_but_not_its_condition() -> None:
    element = ET.fromstring(
        '<FragmentConditionne><Condition><estVrai var="T10275"/></Condition>'
        '<Liste type="puce"><Item><Paragraphe>Justificatif complémentaire</Paragraphe></Item></Liste>'
        "</FragmentConditionne>"
    )
    assert render_element(element) == ["- Justificatif complémentaire"]


def test_online_service_rendered_by_its_title() -> None:
    element = ET.fromstring(
        '<ServiceEnLigne ID="R1" URL="https://exemple.fr" type="Téléservice">'
        "<Titre>Pré-demande en ligne</Titre><Source ID=\"R2\">ANTS</Source></ServiceEnLigne>"
    )
    assert render_element(element) == ["Pré-demande en ligne"]
