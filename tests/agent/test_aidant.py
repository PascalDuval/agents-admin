"""Tests du repérage de la personne aidée (mode aidant, J12)."""

import pytest

from agent_admin.agent.aidant import FEMININ, MASCULIN, PLURIEL, AidedPerson, find_aided_person, instruction


@pytest.mark.parametrize("question, designation, gender", [
    ("Mon père a 85 ans et ne peut plus vivre seul sans aide, quelles aides existent ?", "votre père", MASCULIN),
    ("Ma mère a une petite retraite, peut-elle avoir une mutuelle gratuite ?", "votre mère", FEMININ),
    ("ma grand-mère ne peut plus sortir de chez elle", "votre grand-mère", FEMININ),
    ("Mon Grand Père est en Ehpad", "votre grand-père", MASCULIN),
    ("Mon fils de 17 ans veut un passeport", "votre fils", MASCULIN),
    ("Mes parents sont âgés, comment les aider ?", "vos parents", PLURIEL),
    ("MA SOEUR est handicapée", "votre sœur", FEMININ),
    ("Comment faire une procuration pour ma maman ?", "votre mère", FEMININ),
])
def test_kinship_is_found_with_gender(question, designation, gender):
    assert find_aided_person(question) == AidedPerson(designation=designation, gender=gender)


def test_first_person_named_wins():
    person = find_aided_person("Ma mère s'occupe de mon père, peut-elle avoir une aide ?")
    assert person == AidedPerson("votre mère", FEMININ)


@pytest.mark.parametrize("question", [
    "Comment renouveler ma carte d'identité ?",
    "Je déménage, qui dois-je prévenir ?",
    "Ma pension de retraite est-elle imposable ?",  # « ma pe… » ne doit pas être pris pour « ma mère »
])
def test_no_kinship_gives_none(question):
    assert find_aided_person(question) is None


def test_instruction_names_designation_pronoun_and_forbids_votre_proche():
    text = instruction(AidedPerson("votre père", MASCULIN))
    assert "« votre père »" in text and "masculin" in text and "« il »" in text
    assert "jamais par « votre proche »" in text


def test_instruction_without_gender():
    text = instruction(AidedPerson("votre enfant", ""))
    assert "« votre enfant »" in text and "()" not in text
