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

ATTEMPTS = 2  # un nouvel essai si la réponse est invalide ou en cas d'erreur (J12)
# R2 : prompt nettoyé (J10) ; R3 : circonstances décisives gardées, mot courant et terme officiel (J23).
# Entre dans la clé du cache de reformulation : changer le prompt = changer la version.
PROMPT_VERSION = "R3"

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
question le dit (exemple : « passeport perte mineur » plutôt que « passeport »). \
**Garder les circonstances décisives** de la question, celles qui changent la démarche : personne qui ne peut \
pas se déplacer (« déplacement à domicile »), enfant gravement malade ou hospitalisé (« enfant malade soins \
présence parentale »), âge, handicap, maladie, nationalité étrangère, grossesse, hospitalisation, décès. \
**Mettre le mot courant et le terme officiel** des fiches quand ils diffèrent (exemples : « trop-perçu » → \
« trop-perçu versé à tort indu remboursement » ; « carte grise » → « carte grise certificat d'immatriculation » ; \
« chômage » → « chômage allocation retour à l'emploi »).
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
Question : « je veux me pacser, quels papiers il faut ? »
Réponse : {"question_corrigee": "Je veux me pacser, quels papiers faut-il ?", \
"requete_recherche": "pacte civil de solidarité pièces à fournir enregistrement mairie", "pour_un_proche": false, \
"titre_ideal": "Conclure un pacte civil de solidarité (Pacs)", "situation_personne": "", "besoin_aidant": ""}

Exemple 2 (question d'aidant, démarche liée à la situation) :
Question : « Ma voisine âgée a reçu une amende et ne peut pas sortir de chez elle, comment la contester ? »
Réponse : {"question_corrigee": "Une personne âgée qui ne peut pas sortir de chez elle a reçu une amende, comment la contester ?", \
"requete_recherche": "contestation amende forfaitaire majoration procédure", "pour_un_proche": true, \
"titre_ideal": "Contester une amende forfaitaire", "situation_personne": "contester amende personne âgée \
ne pouvant pas sortir", "besoin_aidant": "aidant démarche contestation amende"}

Exemple 3 (question normale, sans proche) :
Question : « mon voisin a abîmé ma clôture, puis-je le faire payer ? »
Réponse : {"question_corrigee": "Mon voisin a abîmé ma clôture, puis-je le faire payer ?", \
"requete_recherche": "dégradation clôture voisin réparation dommages responsabilité", "pour_un_proche": false, \
"titre_ideal": "Dégradation causée par un voisin", "situation_personne": "", "besoin_aidant": ""}

Exemple 4 (question d'aidant, la circonstance change la démarche) :
Question : « Mon mari a 80 ans, il est malvoyant et n'arrive pas à faire sa déclaration d'impôts sur internet »
Réponse : {"question_corrigee": "Mon mari a 80 ans, il est malvoyant et n'arrive pas à faire sa déclaration \
d'impôts sur internet.", "requete_recherche": "déclaration revenus papier impossibilité internet personne âgée \
malvoyante", "pour_un_proche": true, "titre_ideal": "Déclaration de revenus : en ligne ou sur papier ?", \
"situation_personne": "personne âgée 80 ans malvoyante ne pouvant pas utiliser internet", "besoin_aidant": ""}"""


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


def corrected_question(content: str) -> str:
    """Question corrigée d'une réponse par ailleurs invalide (mots-clés absents…), sinon chaîne vide."""
    try:
        data = json.loads(content)
    except (TypeError, ValueError):
        return ""
    corrected = data.get("question_corrigee") if isinstance(data, dict) else None
    return corrected.strip() if isinstance(corrected, str) else ""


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
    corrected = ""
    for attempt in range(1, ATTEMPTS + 1):
        content = ""
        try:
            content = llm.chat(
                [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}],
                model=config.MODEL_SMALL, json_mode=True, temperature=0.0, seed=config.RANDOM_SEED,
            )
            return parse_reformulation(content, question)
        except Exception as error:  # noqa: BLE001 - toute erreur -> nouvel essai, puis question brute
            corrected = corrected_question(content) or corrected
            if attempt == ATTEMPTS:
                logger.warning("Reformulation impossible, question brute utilisée : %s", error)
            else:
                logger.info("Reformulation invalide (%s), nouvel essai", error)
    if corrected:  # J15 : la question corrigée (sans fautes de frappe) vaut mieux que la question brute
        return Reformulation.raw(corrected)
    return Reformulation.raw(question)
