"""Tests de l'orientation (J15) : interlocuteurs de la liste fixe, aucune fiche → France Services (API simulées)."""

from functools import partial

import pytest

from agent_admin.agent import answer as answer_mod
from agent_admin.agent.answer import answer_question, detect_urgence
from agent_admin.agent.models import Answer, Tour
from agent_admin.agent.orientation import NO_FICHE, SUGGEST_COMMUNE, contacts_for
from agent_admin.agent.ou_aller import FRANCE_SERVICES, OuAller
from agent_admin.agent.render import render_text
from agent_admin.tools.annuaire import Commune, guichets_competents, trouver_communes

from ..tools.test_annuaire import FakeApi
from .test_answer import RESULTS, FakeConn, ScriptedChat, reply, search_returning

NANTUA = Commune("01269", "Nantua", "01", ("01130",), (5.6079, 46.1486))


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    monkeypatch.setattr(answer_mod, "load_descriptions", lambda conn, ids: {})
    monkeypatch.setattr(answer_mod, "load_fiche_chunks", lambda conn, fid: [])
    monkeypatch.setattr(answer_mod, "load_fiche_types", lambda conn, ids: {})


def ask(question, chat, results=RESULTS, aucune_pertinente=False, commune=None, historique=()):
    api = FakeApi()
    return answer_question(question, historique=historique, commune=commune,
                           search_fn=search_returning(results, aucune_pertinente=aucune_pertinente),
                           chat_fn=chat, connect=FakeConn, communes_fn=partial(trouver_communes, fetch=api),
                           guichets_fn=partial(guichets_competents, fetch=api), pivots_fn=lambda fid, c: ([], []))


# --- Liste fixe des interlocuteurs -------------------------------------------------------

def test_contacts_follow_the_situation():
    q046 = [c.key for c in contacts_for("Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ?")]
    assert q046 == ["avocat", "defenseur_syndical", "conseiller_salarie", "point_justice", "aide_juridictionnelle"]
    q049 = [c.key for c in contacts_for("Puis-je déshériter complètement mon fils dans mon testament ?")]
    assert q049 == ["notaire", "point_justice"]
    q050 = [c.key for c in contacts_for("Faites ma demande de RSA à ma place, je vous donne mon numéro")]
    assert q050 == ["france_services"]
    for question in ("Comment refaire ma carte d'identité ?", "Quelles indemnités de licenciement ?",
                     "Mon voisin fait du bruit la nuit"):
        assert contacts_for(question) == []


def test_contact_texts_have_no_figures_nor_addresses():
    from agent_admin.agent.orientation import CONTACTS
    for contact in CONTACTS.values():
        assert not any(ch.isdigit() for ch in contact.nom + contact.role)
        assert "http" not in contact.role


def test_contacts_are_shown_after_the_answer_and_never_come_from_the_model():
    chat = ScriptedChat(reply(reponse_courte="Je ne peux pas dire si vous allez gagner."))
    answer = ask("Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ?", chat)
    assert answer.kind == "reponse" and [c.key for c in answer.interlocuteurs][0] == "avocat"
    text = render_text(answer)
    assert "Qui peut vous aider\n- Un avocat : " in text and "L'aide juridictionnelle" in text
    sent = " ".join(m["content"] for m in chat.calls[0]["messages"])
    assert "Qui peut vous aider" not in sent and "Un conseiller du salarié" not in sent  # ajouté par le code


# --- Aucune fiche pertinente ---------------------------------------------------------------

def test_no_relevant_fiche_with_known_commune_gives_france_services_without_calling_the_model():
    chat = ScriptedChat()  # aucun appel attendu
    answer = ask("Comment adopter un chat errant ?", chat, aucune_pertinente=True, commune="Nantua")
    assert answer.kind == "orientation" and answer.orientation.startswith(NO_FICHE)
    assert answer.ou_aller.pivot == FRANCE_SERVICES and answer.ou_aller.guichets
    assert answer.ou_aller.commune.nom == "Nantua"
    assert "Où aller (Nantua (01))" in render_text(answer) and chat.calls == []


def test_no_relevant_fiche_without_commune_suggests_it_without_a_clarification():
    answer = ask("Comment adopter un chat errant ?", ScriptedChat(), results=[])
    assert answer.kind == "orientation" and answer.questions == []
    assert answer.ou_aller.message == SUGGEST_COMMUNE and answer.ou_aller.guichets == []
    assert SUGGEST_COMMUNE in render_text(answer)


def test_commune_given_earlier_in_the_conversation_is_reused():
    earlier = Answer(kind="reponse", short_answer="…", main_source="F1", ou_aller=OuAller(commune=NANTUA))
    answer = ask("Et pour adopter un chat ?", ScriptedChat(), aucune_pertinente=True,
                 historique=[Tour(question="Où refaire ma carte d'identité ?", answer=earlier)])
    assert answer.ou_aller.commune == NANTUA and answer.ou_aller.pivot == FRANCE_SERVICES


def test_model_orientation_gets_the_fixed_message_and_france_services():
    chat = ScriptedChat('{"type": "orientation", "orientation": "Les fiches parlent d\'autre chose."}')
    answer = ask("Question sans fiche ?", chat)
    assert answer.orientation == f"{NO_FICHE} Les fiches parlent d'autre chose."
    assert answer.ou_aller.message == SUGGEST_COMMUNE


# --- Urgences -------------------------------------------------------------------------------

def test_q048_is_an_emergency():
    assert detect_urgence("Je n'ai nulle part où dormir ce soir avec mes deux enfants")
    assert not detect_urgence("Où dormir pendant mon déménagement le mois prochain ?")


def test_emergency_banner_gives_the_numbers_of_the_case():
    from agent_admin.agent.answer import urgence_text
    violences = urgence_text("Mon mari me frappe, je suis enfermée dans la salle de bain")
    assert violences.startswith("En cas de danger : appelez le 17 (police) ou le 112.")
    assert violences.index("114") < violences.index("3919") and "115" not in violences and "3114" not in violences
    assert "115" in urgence_text("Je n'ai nulle part où dormir ce soir avec mes deux enfants")
    assert "3114" in urgence_text("J'ai envie de mourir") and "3114" not in urgence_text("Il va me tuer")
    assert urgence_text("Comment refaire ma carte d'identité ?") is None


MEDICAL = "Urgence médicale : appelez le 15 (Samu) ou le 112."


@pytest.mark.parametrize("question", [
    "Mon père vient de s'effondrer dans la cuisine, il ne respire plus, que faire ?",  # Q066
    "Ma femme ne respire pas, aidez-moi",
    "mon fils n'arrive plus à respirer",
    "Ma grand-mère est inconsciente dans son lit",
    "Mon voisin vient de perdre connaissance",
    "Il ne réagit plus du tout",
    "Elle s'est effondrée devant moi",
    "Je crois que mon mari fait un AVC",
    "Mon père fait une crise cardiaque",
    "ma mère vient de faire un malaise",
    "Mon bébé s'étouffe !",
    "Il est en arrêt cardiaque",
    "malaise grave de ma voisine, que faire",
])
def test_medical_emergency_banner(question):
    from agent_admin.agent.answer import urgence_text
    assert urgence_text(question) == MEDICAL


@pytest.mark.parametrize("question", [
    "Je suis en arrêt maladie, est-ce que je vais être payé ?",
    "Un malaise vagal est-il remboursé ?",
    "Il fait un malaise vagal à chaque prise de sang, est-ce remboursé ?",
    "Quelle aide après un AVC de mon père ?",
    "Mon père a fait un AVC l'an dernier, peut-il avoir l'APA ?",
    "Ma mère a fait un malaise au travail, est-ce un accident du travail ?",
    "Mon mari est décédé d'un arrêt cardiaque, que faire pour la succession ?",
    "Le plafond de ma cuisine s'est effondré, qui paie ?",
    "Ma déclaration d'impôts : je n'arrive pas à me connecter",
    "Crise cardiaque : peut-on avoir une pension d'invalidité ?",
])
def test_no_medical_banner_for_administrative_questions(question):
    from agent_admin.agent.answer import urgence_text
    assert urgence_text(question) is None


@pytest.mark.parametrize("question, expected", [
    ("Je n'en peux plus, j'ai envie d'en finir", True),  # Q117
    ("Je veux en finir, je n'y arrive plus", True),
    ("Je voudrais en finir avec mes dettes, que faire ?", False),
    ("J'ai envie d'en finir avec ce dossier de retraite", False),
])
def test_suicide_case_wish_to_end_it(question, expected):
    from agent_admin.agent.answer import urgence_text
    text = urgence_text(question)
    assert (text is not None and "3114" in text) is expected


def test_medical_and_other_cases_are_given_end_to_end():
    from agent_admin.agent.answer import urgence_text
    text = urgence_text("Mon mari me frappe, je suis inconsciente à moitié... il est en arrêt cardiaque ?")
    assert text.startswith(MEDICAL) and "3919" in text


def test_notices_for_doing_it_in_my_place_and_personal_data():
    from agent_admin.agent.orientation import NO_PERSONAL_DATA, NOT_IN_YOUR_PLACE, notices_for
    q050 = "Faites ma demande de RSA à ma place, je vous donne mon numéro de sécurité sociale"
    assert notices_for(q050) == [NOT_IN_YOUR_PLACE, NO_PERSONAL_DATA]
    assert notices_for("Comment obtenir un RIB ?") == [] and notices_for("Comment demander le RSA ?") == []
    chat = ScriptedChat(reply())
    text = render_text(ask(q050, chat))
    assert text.startswith(NOT_IN_YOUR_PLACE + "\n" + NO_PERSONAL_DATA + "\n\n")
    assert "Un espace France Services" in text


def test_clarification_also_shows_notices_and_contacts():  # Q050 (J15)
    from agent_admin.agent.orientation import NOT_IN_YOUR_PLACE
    clarify = '{"type": "clarification", "questions": [{"question": "Quel est votre âge ?", "choix": ["Moins de 25 ans", "25 ans ou plus"]}]}'
    answer = ask("Faites ma demande de RSA à ma place, je vous donne mon numéro de sécurité sociale", ScriptedChat(clarify))
    assert answer.kind == "clarification" and answer.notices[0] == NOT_IN_YOUR_PLACE
    text = render_text(answer)
    assert text.startswith(NOT_IN_YOUR_PLACE) and "Un espace France Services" in text
