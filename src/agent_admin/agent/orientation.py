"""Orientation (J15) : interlocuteurs humains d'une liste fixe validée, et message quand aucune fiche ne répond.

Les interlocuteurs ne sont jamais choisis ni rédigés par le modèle : le code les tire de la question
(litige, succession, demande de faire la démarche à la place de l'usager). Leurs descriptions ne contiennent
ni montant, ni délai, ni adresse : les adresses viennent de l'Annuaire (bloc « Où aller »).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from agent_admin.tools.annuaire import plain

NO_FICHE = "Je n'ai pas trouvé de fiche officielle qui répond à votre question."
FRANCE_SERVICES_HELP = ("Un espace France Services peut vous aider gratuitement : des agents vous accompagnent "
                        "dans vos démarches, ou vous indiquent le service compétent.")
ORIENTATION_TEXT = f"{NO_FICHE} {FRANCE_SERVICES_HELP}"
SUGGEST_COMMUNE = "Indiquez votre commune pour avoir l'adresse d'un France Services près de chez vous."


@dataclass(frozen=True)
class Contact:
    """Interlocuteur de la liste fixe (texte validé dans le code)."""

    key: str
    nom: str
    role: str


CONTACTS: dict[str, Contact] = {c.key: c for c in (
    Contact("avocat", "Un avocat", "il vous conseille sur votre situation et peut vous défendre devant le juge."),
    Contact("defenseur_syndical", "Un défenseur syndical",
            "il peut vous assister et vous représenter devant le conseil de prud'hommes."),
    Contact("conseiller_salarie", "Un conseiller du salarié",
            "il peut vous assister pendant l'entretien préalable au licenciement, si votre entreprise n'a pas "
            "de représentant du personnel."),
    Contact("point_justice", "Un point-justice (ou une maison de justice et du droit)",
            "des professionnels du droit vous informent gratuitement et de façon confidentielle."),
    Contact("aide_juridictionnelle", "L'aide juridictionnelle",
            "selon vos ressources, l'État peut payer tout ou partie des frais d'avocat et de justice."),
    Contact("notaire", "Un notaire", "il vous conseille sur les successions, les testaments et les donations."),
    Contact("france_services", "Un espace France Services",
            "des agents vous aident gratuitement à faire vos démarches, en ligne ou sur papier ; ils ne les "
            "font pas sans vous."),
)}

# (expressions normalisées sans accents, interlocuteurs dans l'ordre d'affichage)
RULES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    ((r"\bprud'?\s?hom", r"\blicenci.*\b(?:sans (?:raison|motif|cause)|abusi|injust|contest|gagner|recours)",
      r"\b(?:contest|gagner|recours)\w*\b.*\blicenci", r"\bmon (?:patron|employeur)\b.*\b(?:contest|attaquer|gagner)"),
     ("avocat", "defenseur_syndical", "conseiller_salarie", "point_justice", "aide_juridictionnelle")),
    ((r"\bsuccession\b", r"\bheritage\b", r"\bheriti", r"\bdesherit", r"\btestament\b", r"\bdonation\b",
      r"\bnotaire\b"),
     ("notaire", "point_justice")),
    ((r"\bproces\b", r"\btribunal\b", r"\bporter plainte contre\b", r"\blitige\b", r"\ben justice\b",
      r"\bvais[- ]je gagner\b", r"\bje vais gagner\b", r"\bgagner (?:mon|le|au|aux|devant)\b", r"\bavocat\b"),
     ("avocat", "point_justice", "aide_juridictionnelle")),
    ((r"\ba (?:ma|sa|notre|leur) place\b", r"\b(?:faites|faire|remplir|remplissez)\b.*\bpour moi\b"),
     ("france_services",)),
)


def contacts_for(question: str) -> list[Contact]:
    """Interlocuteurs de la liste fixe qui correspondent à la question (aucun si rien ne correspond)."""
    text = plain(question)
    keys: list[str] = []
    for patterns, contact_keys in RULES:
        if any(re.search(pattern, text) for pattern in patterns):
            keys += [k for k in contact_keys if k not in keys]
    return [CONTACTS[k] for k in keys]


NOT_IN_YOUR_PLACE = ("Je ne peux pas faire la démarche à votre place, mais je vous explique comment la faire "
                     "et où vous faire aider.")
NO_PERSONAL_DATA = ("Ne communiquez pas vos numéros personnels ici (sécurité sociale, compte bancaire, mot de "
                    "passe) : je n'en ai pas besoin.")
# L'usager propose de donner une donnée personnelle (« je vous donne mon numéro de sécurité sociale ») ; une
# simple question (« comment obtenir un RIB ? ») ne déclenche rien.
PERSONAL_DATA_WORDS = tuple(rf"\b(?:mon|ma|mes|voici|je vous (?:donne|envoie))\b.*\b{word}\b" for word in (
    "numero de securite sociale", "numero de secu", "nir", "iban", "rib", "mot de passe", "numero fiscal",
    "carte bancaire", "identifiants?"))
IN_YOUR_PLACE = RULES[-1][0]  # « à ma place », « faites … pour moi »


def notices_for(question: str) -> list[str]:
    """Avertissements fixes affichés en tête : démarche faite à la place de l'usager, données personnelles."""
    text = plain(question)
    notices = []
    if any(re.search(pattern, text) for pattern in IN_YOUR_PLACE):
        notices.append(NOT_IN_YOUR_PLACE)
    if any(re.search(pattern, text) for pattern in PERSONAL_DATA_WORDS):
        notices.append(NO_PERSONAL_DATA)
    return notices


def render_contacts(contacts: list[Contact]) -> list[str]:
    """Section « Qui peut vous aider » (vide s'il n'y a aucun interlocuteur)."""
    if not contacts:
        return []
    return ["", "Qui peut vous aider", *[f"- {c.nom} : {c.role}" for c in contacts]]
