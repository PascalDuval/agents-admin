"""Orchestration de la réponse : urgence, recherche, contexte, appel au modèle, validation, habillage."""

from __future__ import annotations

import json
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from agent_admin import config, db, llm
from agent_admin.llm import ChatResult
from agent_admin.agent.aidant import find_aided_person
from agent_admin.agent.context import BUDGET_WORDS, Context, FicheMaterial, build_context, words
from agent_admin.agent.models import ANSWER_TYPES, Answer, Lead, Sourced, SourceInfo
from agent_admin.agent.prompts import SYSTEM_PROMPT, user_message
from agent_admin.agent.verify import split_sentences, unverified_figures
from agent_admin.index.models import SearchResult
from agent_admin.index.reformulate import Reformulation
from agent_admin.index.search import load_descriptions, load_fiche_chunks, search

TEMPERATURE = 0.2
TIMEOUT_SECONDS = 45.0
MAX_TOKENS = 1200
MAX_STEPS = 4
MAX_LEADS = 3
MAX_TO_KNOW = 1
MAX_DOCUMENTS = 10
MAX_SHORT_SENTENCES = 2

URGENCE_TEXTE = (
    "En cas d'urgence : 17 (police), 112 (urgences européennes), SMS au 114 (personnes sourdes ou malentendantes), "
    "115 (personnes sans abri), 3919 (violences conjugales), 3114 (prévention du suicide)."
)
ORIENTATION_GENERIQUE = (
    "Je n'ai pas trouvé de fiche qui réponde précisément à votre question. Vous pouvez vous adresser à un point "
    "France Services, qui vous accompagne gratuitement, ou au service qui gère votre démarche (mairie, Caf, "
    "Assurance retraite…)."
)

# Expressions normalisées (minuscules, sans accents) : une urgence vitale ou sociale, pas un mot isolé.
URGENCE_EXPRESSIONS: tuple[str, ...] = (
    "suicid", "me tuer", "envie de mourir", "en finir avec la vie",
    "me frappe", "me bat", "violences conjugales", "violences en cours",
    "sans abri", "dormir dehors", "dors dehors", "dehors ce soir", "rue ce soir", "pas de toit ce soir",
    "danger immediat", "menace de mort", "menacee de mort", "va me tuer",
)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def detect_urgence(question: str) -> bool:
    """Vrai si la question contient une expression d'urgence vitale ou sociale."""
    normalized = _normalize(question)
    return any(expression in normalized for expression in URGENCE_EXPRESSIONS)


def _orientation(urgence: str | None, warnings: Sequence[str] = ()) -> Answer:
    return Answer(kind="orientation", short_answer="", main_source="", urgence=urgence,
                  orientation=ORIENTATION_GENERIQUE, warnings=list(warnings))


class _Checker:
    """Contrôle des éléments sourcés : une source hors contexte fait retirer l'élément et le compte."""

    def __init__(self, allowed: Sequence[str]) -> None:
        self.allowed = set(allowed)
        self.removed = 0

    def text_and_source(self, item: Any, label: str) -> tuple[str, str] | None:
        if not isinstance(item, dict):
            raise ValueError(f"{label} : un élément n'est pas un objet")
        text, source = item.get("texte"), item.get("source")
        if not isinstance(text, str) or not text.strip() or not isinstance(source, str):
            raise ValueError(f"{label} : texte ou source manquant")
        if source not in self.allowed:
            self.removed += 1
            return None
        return text.strip(), source

    def sourced(self, item: Any, label: str) -> Sourced | None:
        found = self.text_and_source(item, label)
        return Sourced(text=found[0], source=found[1]) if found else None

    def sourced_list(self, items: Any, label: str, limit: int, warnings: list[str]) -> list[Sourced]:
        if not isinstance(items, list):
            raise ValueError(f"{label} : une liste est attendue")
        kept = [s for s in (self.sourced(i, label) for i in items) if s is not None]
        if len(kept) > limit:
            warnings.append(f"{label} : {len(kept)} éléments, limité à {limit}")
        return kept[:limit]

    def leads(self, items: Any, warnings: list[str]) -> list[Lead]:
        if not isinstance(items, list):
            raise ValueError("pistes : une liste est attendue")
        kept: list[Lead] = []
        for item in items:
            found = self.text_and_source(item, "pistes")
            if found is None:
                continue
            title = item.get("titre") if isinstance(item.get("titre"), str) else ""
            kept.append(Lead(title=title.strip(), text=found[0], source=found[1]))
        if len(kept) > MAX_LEADS:
            warnings.append(f"pistes : {len(kept)} éléments, limité à {MAX_LEADS}")
        return kept[:MAX_LEADS]


def parse_answer(content: str, allowed: Sequence[str], fallback_source: str) -> Answer:
    """Lit et contrôle la réponse du modèle ; lève ValueError si elle n'a pas la bonne forme."""
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("la réponse n'est pas un objet JSON")
    kind = data.get("type")
    if kind not in ANSWER_TYPES:
        raise ValueError("type doit valoir « reponse » ou « orientation »")
    warnings: list[str] = []
    if kind == "orientation":
        text = data.get("orientation")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("type « orientation » sans texte d'orientation")
        return Answer(kind=kind, short_answer="", main_source=fallback_source, orientation=text.strip())

    short = data.get("reponse_courte")
    if not isinstance(short, str) or not short.strip():
        raise ValueError("reponse_courte absente ou vide")
    main = data.get("source_principale")
    if not isinstance(main, str):
        raise ValueError("source_principale absente")
    replaced = main not in allowed
    if replaced:
        warnings.append(f"source_principale {main} inconnue : fiche n° 1 de la recherche utilisée")
        main = fallback_source

    checker = _Checker(allowed)
    cost = data.get("cout")
    delay = data.get("delai")
    where = data.get("ou_sadresser")
    answer = Answer(
        kind=kind,
        short_answer=short.strip(),
        main_source=main,
        main_source_replaced=replaced,
        steps=checker.sourced_list(data.get("etapes"), "etapes", MAX_STEPS, warnings),
        documents=checker.sourced_list(data.get("pieces"), "pieces", MAX_DOCUMENTS, warnings),
        cost=checker.sourced(cost, "cout") if cost is not None else None,
        delay=checker.sourced(delay, "delai") if delay is not None else None,
        where=checker.sourced(where, "ou_sadresser") if where is not None else None,
        leads=checker.leads(data.get("pistes"), warnings),
        to_know=checker.sourced_list(data.get("a_savoir"), "a_savoir", MAX_TO_KNOW, warnings),
    )
    answer.removed_count = checker.removed
    if len(split_sentences(answer.short_answer)) > MAX_SHORT_SENTENCES:
        warnings.append(f"reponse_courte : plus de {MAX_SHORT_SENTENCES} phrases")
    answer.warnings = warnings
    return answer


def check_citations(answer: Answer, blocks: dict[str, str], question_texts: Sequence[str]) -> Answer:
    """Retire les éléments dont un chiffre est absent de la fiche citée ; nettoie la réponse courte.

    Si la réponse courte n'a plus aucune phrase vérifiée, la réponse devient une orientation générique.
    """
    if answer.kind != "reponse":
        return answer
    removed: list[str] = []

    def bad(text: str, source: str, label: str) -> bool:
        missing = unverified_figures(text, [blocks.get(source, ""), *question_texts])
        if missing:
            removed.append(f"{label} : {', '.join(missing)} absent de {source}, élément retiré")
        return bool(missing)

    answer.steps = [s for s in answer.steps if not bad(s.text, s.source, "etapes")]
    answer.documents = [s for s in answer.documents if not bad(s.text, s.source, "pieces")]
    answer.to_know = [s for s in answer.to_know if not bad(s.text, s.source, "a_savoir")]
    answer.leads = [lead for lead in answer.leads if not bad(f"{lead.title} {lead.text}", lead.source, "pistes")]
    for name, label in (("cost", "cout"), ("delay", "delai"), ("where", "ou_sadresser")):
        item: Sourced | None = getattr(answer, name)
        if item is not None and bad(item.text, item.source, label):
            setattr(answer, name, None)
    answer.unverified_count = len(removed)

    # Réponse courte : vérifiée contre la source principale et les fiches citées par les éléments restants.
    references = [blocks.get(fid, "") for fid in answer.cited_ids()] + list(question_texts)
    kept = [s for s in split_sentences(answer.short_answer) if not unverified_figures(s, references)]
    if len(kept) < len(split_sentences(answer.short_answer)):
        removed.append("reponse_courte : phrase avec un chiffre non vérifié retirée")
    answer.warnings += removed
    if not kept:
        return _orientation(answer.urgence, warnings=[*answer.warnings,
                                                       "réponse courte entièrement non vérifiée : orientation"])
    answer.short_answer = " ".join(kept)
    return answer


def _materials(results: Sequence[SearchResult], connect: Callable[[], Any]) -> list[FicheMaterial]:
    with connect() as conn:
        descriptions = load_descriptions(conn, [r.fiche_id for r in results])
        main_chunks = load_fiche_chunks(conn, results[0].fiche_id)
    return [FicheMaterial(result=r, description=descriptions.get(r.fiche_id, ""),
                          chunks=main_chunks if i == 0 else [])
            for i, r in enumerate(results)]


def _call_model(messages: list[dict[str, str]], chat_fn: Callable[..., ChatResult], model: str,
                reasoning_effort: str | None) -> ChatResult:
    """Un seul nouvel essai, et seulement en cas d'erreur réseau ou de limite de débit."""
    for attempt in (1, 2):
        try:
            return chat_fn(messages, model=model, json_mode=True, temperature=TEMPERATURE,
                           timeout=TIMEOUT_SECONDS, max_tokens=MAX_TOKENS, reasoning_effort=reasoning_effort)
        except Exception as error:  # noqa: BLE001 - tri ci-dessous
            if attempt == 2 or not llm.is_retryable(error):
                raise
    raise AssertionError("inatteignable")


def answer_question(question: str, *, aidant: bool = False, model: str = config.MODEL_ANSWER,
                    reasoning_effort: str | None = config.ANSWER_REASONING_EFFORT,
                    search_fn: Callable[..., tuple[Reformulation, list[SearchResult]]] = search,
                    chat_fn: Callable[..., ChatResult] = llm.chat_result,
                    connect: Callable[[], Any] = db.connect) -> Answer:
    """Répond à une question à partir des fiches : urgence d'abord, puis recherche et modèle."""
    urgence = URGENCE_TEXTE if detect_urgence(question) else None
    start = time.perf_counter()
    reformulation, results = search_fn(question, k=5, connect=connect)
    search_seconds = time.perf_counter() - start
    if aidant:
        reformulation = replace(reformulation, pour_un_proche=True)
    if not results or reformulation.aucune_pertinente is True:
        return _orientation(urgence)

    materials = _materials(results, connect)
    context: Context = build_context(materials, budget=BUDGET_WORDS)
    main_id = results[0].fiche_id
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message(question, context.text, reformulation.pour_un_proche,
                                                  reformulation.besoin_aidant,
                                                  corrected=reformulation.question_corrigee,
                                                  aided=find_aided_person(question))},
    ]
    model_start = time.perf_counter()
    answer: Answer | None = None
    prompt_tokens = completion_tokens = model_calls = 0
    for attempt in (1, 2):
        result = _call_model(messages, chat_fn, model, reasoning_effort)
        model_calls += 1
        prompt_tokens += result.prompt_tokens
        completion_tokens += result.completion_tokens
        raw = result.text
        try:
            answer = parse_answer(raw, context.fiche_ids, main_id)
            answer.json_attempts = attempt
            break
        except ValueError as error:
            if attempt == 2:
                break
            if raw.strip():
                messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content": f"Ta réponse n'était pas un JSON valide : {error}. "
                                                        "Réponds uniquement par l'objet JSON demandé."})
    model_seconds = time.perf_counter() - model_start
    cost = (prompt_tokens * config.PRICE_LARGE_IN + completion_tokens * config.PRICE_LARGE_OUT) / 1_000_000
    debug = {
        "fiches": [{"id": m.result.fiche_id, "titre": m.result.titre} for m in materials],
        "contexte": context.text,
        "mots_contexte": words(context.text),
        "duree_recherche_s": round(search_seconds, 2),
        "duree_modele_s": round(model_seconds, 2),
        "appels_modele": model_calls,
        "tokens_entree": prompt_tokens,
        "tokens_sortie": completion_tokens,
        "cout_modele_dollars": round(cost, 6),
        "modele": model,
        "reasoning_effort": reasoning_effort,
    }
    if answer is None:
        answer = _orientation(urgence, warnings=["réponse du modèle invalide après 2 essais"])
        answer.debug = debug
        return answer

    answer.urgence = urgence
    checked = check_citations(answer, context.blocks, [question, reformulation.question_corrigee])
    if checked is not answer:  # plus rien de vérifié : orientation générique
        checked.debug = debug
        return checked

    infos = {m.result.fiche_id: SourceInfo(fiche_id=m.result.fiche_id, title=m.result.titre,
                                           url=m.result.url, date_maj=m.result.date_maj)
             for m in materials}
    answer.sources = {fid: infos[fid] for fid in context.fiche_ids}
    answer.urgence = urgence
    answer.debug = debug
    return answer
