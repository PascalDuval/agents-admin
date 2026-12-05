"""Reformulation de la question avant la recherche (Mistral Small, réponse JSON).

En cas d'échec (réseau, JSON invalide, champ manquant), on continue avec la question
brute : la recherche ne doit jamais planter à cause de cette étape.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from agent_admin import config, llm

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Tu prépares la recherche d'une question posée par un particulier sur les démarches \
administratives françaises (base : fiches Service-Public.gouv.fr). Tu ne réponds pas à la question.

Renvoie uniquement un objet JSON avec ces champs :

Obligatoires :
- "question_corrigee" : la question avec les fautes de frappe et d'orthographe corrigées, \
sens strictement inchangé, sans rien ajouter.
- "requete_recherche" : 5 à 12 mots-clés en vocabulaire administratif, séparés par des espaces, \
sans ponctuation. **Remplacer les mots de parenté** (père, mère, fils, fille, grand-père…) par des termes \
génériques (« personne », « pensionné », « personne âgée », « enfant », « proche ») ou les omettre si \
contexte suffisamment clair. Préciser majeur / mineur, perte / vol, salarié / fonctionnaire si la \
question le dit (exemple : « passeport perte mineur » plutôt que « passeport »).
- "pour_un_proche" : true si la question est posée pour quelqu'un d'autre, sinon false.

Facultatifs (omis ou invalides → chaîne vide) :
- "titre_ideal" : le titre qu'aurait la fiche Service-Public qui répond le mieux, au style des vrais titres \
(« Congé de … », « Allocation … », « Passeport d'un majeur : … »), 3 à 12 mots. Omis si la question \
ne pointe pas clairement vers un titre.
- "situation_personne" : uniquement si pour_un_proche est true. Mots-clés décrivant **la situation de la \
personne aidée, sans aucun mot de parenté**, en la décrivant par son âge, son état ou son statut. Exemple : \
« personne âgée 85 ans perte d'autonomie maintien à domicile aides ». Sinon omis ou vide.
- "besoin_aidant" : si la question laisse voir un besoin de l'aidant lui-même (s'absenter du travail, être \
indemnisé, être soutenu). Mots-clés : « congé de proche aidant salarié ». Sinon omis ou vide.

Exemple 1 (question normale) :
Question : « il y a une erreur dans mn déroulé de carrière sur info-retaite, comment rectifier ? »
Réponse : {"question_corrigee": "Il y a une erreur dans mon relevé de carrière sur Info-Retraite, \
comment la faire rectifier ?", "requete_recherche": "rectifier relevé de carrière retraite erreur \
régularisation périodes justificatifs", "pour_un_proche": false, "titre_ideal": "Je corrige mon relevé de \
carrière", "situation_personne": "", "besoin_aidant": ""}

Exemple 2 (question d'aidant) :
Question : « Ma mère ne peut pas se déplacer, comment lui faire faire une demande de handicap ? »
Réponse : {"question_corrigee": "Une personne en mobilité réduite ne peut pas se déplacer, comment lui \
faire faire une demande de reconnaissance de handicap ?", "requete_recherche": "reconnaissance handicap \
mobilité réduite demande MDPH", "pour_un_proche": true, "titre_ideal": "Demander la reconnaissance du \
handicap (MDPH)", "situation_personne": "personne mobilité réduite déplacement difficile", "besoin_aidant": \
"aidant aider personne mobilité réduite"}

Exemple 3 (remplacement de mots de parenté) :
Question : « Ma mère a une petite retraite, peut-elle avoir une mutuelle gratuite ? »
Réponse : {"question_corrigee": "Une personne à la retraite avec de petits revenus peut-elle avoir une \
mutuelle gratuite ?", "requete_recherche": "personne retraite petits revenus mutuelle gratuite CMU santé", \
"pour_un_proche": true, "titre_ideal": "Complémentaire santé gratuite pour personne retraitée", \
"situation_personne": "personne âgée retraite petit revenu", "besoin_aidant": ""}"""


@dataclass
class Reformulation:
    """Question préparée pour la recherche."""

    question_corrigee: str
    requete_recherche: str
    pour_un_proche: bool = False
    titre_ideal: str = ""
    situation_personne: str = ""
    besoin_aidant: str = ""
    brute: bool = False
    aucune_pertinente: bool | None = None  # défini par rerank, None si pas de reclassement

    @classmethod
    def raw(cls, question: str) -> Reformulation:
        """Repli : la question brute sert aux deux recherches."""
        return cls(question_corrigee=question, requete_recherche=question, pour_un_proche=False, brute=True)


def parse_reformulation(content: str, question: str) -> Reformulation:
    """Lit la réponse JSON du modèle ; lève ValueError si elle est invalide."""
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("la réponse n'est pas un objet JSON")
    corrected = data.get("question_corrigee")
    keywords = data.get("requete_recherche")
    for_relative = data.get("pour_un_proche", False)
    if not isinstance(corrected, str) or not corrected.strip():
        raise ValueError("question_corrigee absente ou vide")
    if not isinstance(keywords, str) or not keywords.strip():
        raise ValueError("requete_recherche absente ou vide")
    if not isinstance(for_relative, bool):
        raise ValueError("pour_un_proche n'est pas un booléen")

    # Champs facultatifs : absent ou invalide → vide
    titre_ideal = data.get("titre_ideal", "")
    if not isinstance(titre_ideal, str):
        titre_ideal = ""
    titre_ideal = titre_ideal.strip()

    situation_personne = data.get("situation_personne", "")
    if not isinstance(situation_personne, str):
        situation_personne = ""
    situation_personne = situation_personne.strip()

    besoin_aidant = data.get("besoin_aidant", "")
    if not isinstance(besoin_aidant, str):
        besoin_aidant = ""
    besoin_aidant = besoin_aidant.strip()

    return Reformulation(
        question_corrigee=corrected.strip(),
        requete_recherche=keywords.strip(),
        pour_un_proche=for_relative,
        titre_ideal=titre_ideal,
        situation_personne=situation_personne,
        besoin_aidant=besoin_aidant,
    )


def reformulate(question: str) -> Reformulation:
    """Corrige la question, en tire des mots-clés administratifs et détecte le mode aidant."""
    question = question.strip()
    if not question:
        return Reformulation.raw(question)
    try:
        content = llm.chat(
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}],
            model=config.MODEL_SMALL, json_mode=True, temperature=0.0,
        )
        return parse_reformulation(content, question)
    except Exception as error:  # noqa: BLE001 - toute erreur -> question brute
        logger.warning("Reformulation impossible, question brute utilisée : %s", error)
        return Reformulation.raw(question)
