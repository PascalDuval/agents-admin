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

Renvoie uniquement un objet JSON avec exactement ces trois champs :
- "question_corrigee" : la question avec les fautes de frappe et d'orthographe corrigées, \
sens strictement inchangé, sans rien ajouter.
- "requete_recherche" : 5 à 12 mots-clés en vocabulaire administratif, séparés par des espaces, \
sans ponctuation (exemple : « bruit la nuit » → « troubles de voisinage tapage nocturne »).
- "pour_un_proche" : true si la question est posée pour quelqu'un d'autre (« ma mère », \
« mon père », « mon fils », « la personne que j'accompagne »…), sinon false.

Exemple :
Question : « il y a une erreur dans mn déroulé de carrière sur info-retaite, comment rectifier ? »
Réponse : {"question_corrigee": "Il y a une erreur dans mon relevé de carrière sur Info-Retraite, \
comment la faire rectifier ?", "requete_recherche": "rectifier relevé de carrière retraite erreur \
régularisation périodes justificatifs", "pour_un_proche": false}"""


@dataclass
class Reformulation:
    """Question préparée pour la recherche."""

    question_corrigee: str
    requete_recherche: str
    pour_un_proche: bool = False
    brute: bool = False  # vrai si la reformulation a échoué (question utilisée telle quelle)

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
    return Reformulation(question_corrigee=corrected.strip(), requete_recherche=keywords.strip(),
                         pour_un_proche=for_relative)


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
