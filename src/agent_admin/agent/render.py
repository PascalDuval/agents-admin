"""Affichage de la réponse : texte lisible (CLI) et JSON (pour la future API)."""

from __future__ import annotations

import json
import re

from agent_admin.agent.models import Answer, Lead, Sourced, SourceInfo
from agent_admin.agent.orientation import render_contacts
from agent_admin.agent.ou_aller import OuAller
from agent_admin.tools.annuaire import LICENCE_ANNUAIRE, render_guichet

LICENCE = "Source : Service-Public.gouv.fr / DILA"
MENTION_IA = "Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche."


def _source_line(info: SourceInfo) -> str:
    return f"{info.title} ({info.url}) — mise à jour le {info.date_maj:%d/%m/%Y}"


def _sourced(item: Sourced) -> str:
    return f"{item.text} [{item.source}]"


def _section(title: str, lines: list[str]) -> list[str]:
    if not lines:
        return []
    return ["", title, *lines]


def _leads(leads: list[Lead]) -> list[str]:
    return [f"- {lead.title} : {lead.text} [{lead.source}]" if lead.title else f"- {lead.text} [{lead.source}]"
            for lead in leads]


def render_text(answer: Answer) -> str:
    """Texte de la réponse, dans l'ordre de la spec : urgence, réponse courte, étapes, pièces, coût…"""
    lines: list[str] = []
    if answer.urgence:
        lines += [answer.urgence, ""]
    if answer.notices:
        lines += [*answer.notices, ""]
    if answer.kind == "orientation":
        lines.append(answer.orientation or "")
        lines += render_ou_aller(answer.ou_aller)
        lines += render_contacts(answer.interlocuteurs)
    elif answer.kind == "clarification":
        lines += render_questions(answer)
        lines += render_contacts(answer.interlocuteurs)
    else:
        lines.append(answer.short_answer)
        numbered = [f"{i}. {_sourced(s)}" for i, s in enumerate(answer.steps, start=1)]
        lines += _section("Étapes", numbered)
        lines += _section("Pièces à fournir", [f"- {_sourced(s)}" for s in answer.documents])
        if answer.cost:
            lines += _section("Coût", [_sourced(answer.cost)])
        if answer.delay:
            lines += _section("Délai", [_sourced(answer.delay)])
        if answer.where:
            lines += _section("Où s'adresser", [_sourced(answer.where)])
        lines += render_ou_aller(answer.ou_aller)
        lines += render_contacts(answer.interlocuteurs)
        lines += _section("Autres pistes", _leads(answer.leads))
        lines += _section("À savoir", [f"- {_sourced(s)}" for s in answer.to_know])
    lines += _sources(answer)
    lines += ["", MENTION_IA]
    return "\n".join(lines) + "\n"


def render_questions(answer: Answer) -> list[str]:
    """Questions de clarification et leurs choix numérotés (« Je ne sais pas » en dernier)."""
    lines = ["Pour bien vous répondre, j'ai besoin d'une précision :"]
    for question in answer.questions:
        lines += ["", question.text]
        lines += [f"  {i}. {choice}" for i, choice in enumerate(question.choices, start=1)]
        if not question.choices:
            lines.append("  (Écrivez le nom de votre commune ou votre code postal.)")
    return lines


def render_ou_aller(ou_aller: OuAller | None) -> list[str]:
    """Bloc « Où aller » : guichets de l'Annuaire (2 au plus), précision, message, mention de licence."""
    if ou_aller is None:
        return []
    title = f"Où aller ({ou_aller.commune.libelle})" if ou_aller.commune else "Où aller"
    lines = ["", title]
    if ou_aller.message:
        lines.append(ou_aller.message)
    for guichet in ou_aller.guichets:
        lines += render_guichet(guichet) + [""]
    if ou_aller.note:
        lines.append(ou_aller.note)
    if ou_aller.guichets:
        lines.append(LICENCE_ANNUAIRE)
    return lines


def _sources(answer: Answer) -> list[str]:
    if not answer.sources:
        return []
    main = answer.sources.get(answer.main_source)
    cited = answer.cited_ids()
    lines = ["", LICENCE]
    if main:
        lines.append(f"Source : {_source_line(main)}")
    others = [info for fid, info in answer.sources.items() if fid != answer.main_source and fid in cited]
    lines += [f"Autre source : {_source_line(info)}" for info in others]
    return lines


URL = re.compile(r"\(?\bhttps?://\S+")
CITATION = re.compile(r"\s*\[[A-Z]{1,2}\d+\]")


def _speakable(text: str) -> str:
    """Texte à lire : sans identifiant de fiche entre crochets, sans lien, espaces normalisés."""
    text = CITATION.sub("", URL.sub("", text))
    return " ".join(text.replace("[", "").replace("]", "").split()).strip(" :")


def render_speech(answer: Answer) -> str:
    """Version texte simple pour la lecture à voix haute (J16) : même ordre que l'affichage, sans crochets,
    sans liens ni sources ; une idée par ligne."""
    lines: list[str] = [*(answer.urgence and [answer.urgence] or []), *answer.notices]
    if answer.kind == "clarification":
        lines.append("Pour bien vous répondre, j'ai besoin d'une précision.")
        for question in answer.questions:
            choices = ", ".join(question.choices[:-1]) + f", ou {question.choices[-1]}" if len(
                question.choices) > 1 else "".join(question.choices)
            lines.append(f"{question.text} {('Choix : ' + choices + '.') if choices else ''}".strip())
    elif answer.kind == "orientation":
        lines.append(answer.orientation or "")
    else:
        lines.append(answer.short_answer)
        lines += [f"Étape {i} : {s.text}" for i, s in enumerate(answer.steps, start=1)]
        lines += [f"Pièce à fournir : {s.text}" for s in answer.documents]
        if answer.cost:
            lines.append(f"Coût : {answer.cost.text}")
        if answer.delay:
            lines.append(f"Délai : {answer.delay.text}")
        if answer.where:
            lines.append(f"Où s'adresser : {answer.where.text}")
    if answer.ou_aller is not None:
        if answer.ou_aller.message:
            lines.append(answer.ou_aller.message)
        for guichet in answer.ou_aller.guichets:
            phones = f" Téléphone : {', '.join(guichet.telephones)}." if guichet.telephones else ""
            lines.append(f"{guichet.nom}, {', '.join(guichet.adresse)}.{phones}")
        if answer.ou_aller.note:  # ex. : vérifier que la mairie délivre les cartes d'identité (lien retiré)
            lines.append(answer.ou_aller.note.split(" : http")[0].rstrip(" :") + ".")
    lines += [f"{c.nom} : {c.role}" for c in answer.interlocuteurs]
    if answer.kind == "reponse":
        lines += [f"Autre piste : {lead.title}. {lead.text}" if lead.title else f"Autre piste : {lead.text}"
                  for lead in answer.leads]
        lines += [f"À savoir : {s.text}" for s in answer.to_know]
    return "\n".join(text for text in (_speakable(line) for line in lines) if text)


def render_json(answer: Answer) -> str:
    return json.dumps(answer.to_dict(), ensure_ascii=False, indent=2) + "\n"


def render_debug(answer: Answer) -> str:
    """Informations de débogage : fiches, durées, coût estimé, avertissements, contexte envoyé."""
    debug = answer.debug
    lines = ["--- débogage ---"]
    lines += [f"Fiche {f['id']} : {f['titre']}" for f in debug.get("fiches", [])]
    lines.append(f"Mots de contexte : {debug.get('mots_contexte', 0)}")
    lines.append(f"Durée recherche : {debug.get('duree_recherche_s', 0)} s · modèle : "
                 f"{debug.get('duree_modele_s', 0)} s · appels : {debug.get('appels_modele', 0)}")
    lines.append(f"Tokens : {debug.get('tokens_entree', 0)} en entrée, {debug.get('tokens_sortie', 0)} en sortie")
    lines.append(f"Coût du modèle de réponse : {debug.get('cout_modele_dollars', 0):.6f} $")
    lines.append(f"Essais JSON : {answer.json_attempts} · éléments retirés : {answer.removed_count} · "
                 f"non vérifiés : {answer.unverified_count}")
    lines += [f"Avertissement : {w}" for w in answer.warnings]
    if answer.main_source_replaced:
        lines.append("Source principale remplacée par la fiche n° 1.")
    lines += ["", "--- contexte envoyé au modèle ---", debug.get("contexte", "")]
    return "\n".join(lines) + "\n"
