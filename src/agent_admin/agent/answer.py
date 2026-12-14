"""Orchestration de la réponse : urgence, recherche, contexte, appel au modèle, validation, habillage."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from agent_admin import config, db, llm
from agent_admin.llm import ChatResult
from agent_admin.agent.aidant import find_aided_person
from agent_admin.agent.context import BUDGET_WORDS, Context, FicheMaterial, build_context, words
from agent_admin.agent.models import (ANSWER_TYPES, UNKNOWN_CHOICE, Answer, ClarifyQuestion, Lead, Sourced,
                                      SourceInfo, Tour)
from agent_admin.agent.orientation import NO_FICHE, ORIENTATION_TEXT, SUGGEST_COMMUNE, contacts_for, notices_for
from agent_admin.agent.ou_aller import (COMMUNE_QUESTION, FRANCE_SERVICES, WHICH_COMMUNE_QUESTION, OuAller,
                                       asks_where, choose_pivot, commune_in_question, find_guichets,
                                       resolve_commune)
from agent_admin.agent.prompts import SYSTEM_PROMPT, user_message
from agent_admin.tools.annuaire import Commune, Guichet, guichets_competents, trouver_communes
from agent_admin.agent.verify import is_deadline, split_sentences, unverified_figures
from agent_admin.index.models import Chunk, SearchResult
from agent_admin.index.reformulate import Reformulation
from agent_admin.index.search import load_descriptions, load_fiche_chunks, load_fiche_types, search

TEMPERATURE = 0.2
TIMEOUT_SECONDS = 45.0
MAX_TOKENS = 1200
MAX_STEPS = 4
MAX_LEADS = 3
MAX_TO_KNOW = 1
MAX_DOCUMENTS = 10
MAX_SHORT_SENTENCES = 2
MAX_QUESTIONS = 2  # questions de clarification, sur toute la conversation
MIN_CHOICES, MAX_CHOICES = 2, 4  # choix proposés, sans compter « Je ne sais pas »
MAX_QUESTION_WORDS = 15
CONTEXT_FICHES = 5  # fiches du contexte
DEVELOPED_FICHES = 2  # fiches développées dans le contexte (J15)
REQUEST_ROOTS = ("demand", "depos", "dossier", "formulaire")  # une étape qui dit comment faire la demande

ORIENTATION_GENERIQUE = ORIENTATION_TEXT  # J15 : « Je n'ai pas trouvé de fiche officielle… » + France Services

# Urgences par cas (J15) : expressions normalisées (minuscules, sans accents, une situation et pas un mot isolé)
# et numéros utiles à ce cas, dans l'ordre où les donner. Textes fixes du code, jamais du modèle.
URGENCE_CAS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    # J23 : situation en cours seulement (« il fait un AVC », « ne respire plus ») ; un événement passé raconté
    # pour une démarche (« a fait un AVC », « aide après un AVC », « malaise vagal », « arrêt maladie ») : rien.
    ("urgence_medicale", (r"\bne respire (?:plus|pas)\b", r"\bn'arrive (?:plus|pas) a respirer\b",
                          r"\b(?:est|reste|semble|a l'air) inconscient", r"\bperd connaissance\b",
                          r"\bvient de perdre connaissance\b", r"\bne reagit plus\b",
                          r"\b(?:il|elle) (?:s'est effondree?|vient de s'effondrer|s'effondre)\b",
                          r"\ben arret cardiaque\b", r"\bs'etouffe\b", r"\bmalaise grave\b",
                          r"(?<!\ba )\bfait (?:un malaise|un avc|une crise cardiaque|un arret cardiaque|une overdose)\b"
                          r"(?! vagal)",
                          r"\bvient de faire (?:un malaise|un avc|une crise cardiaque|un arret cardiaque)\b",
                          r"\best en train de faire (?:un malaise|un avc|une crise cardiaque)\b"),
     "Urgence médicale : appelez le 15 (Samu) ou le 112."),
    ("violences", (r"\bme frappe\b", r"\bme bat\b", r"violences conjugales", r"violences en cours",
                   r"\bva me tuer\b", r"menacee? de mort", r"danger immediat"),
     "En cas de danger : appelez le 17 (police) ou le 112. Si vous ne pouvez pas parler, envoyez un SMS au 114. "
     "Violences conjugales : 3919 (écoute gratuite et anonyme)."),
    ("sans_abri", (r"sans abri", r"dormir dehors", r"dors dehors", r"dehors ce soir", r"rue ce soir",
                   r"pas de toit ce soir", r"nulle part ou dormir", r"ou dormir ce soir"),
     "Pour un hébergement d'urgence : appelez le 115. En cas de danger : 17 (police) ou 112."),
    # J23 : « envie d'en finir » (Q117) seul, mais pas « en finir avec mes dettes ».
    ("suicide", (r"suicid", r"(?<!va )\bme tuer\b", r"envie de mourir", r"en finir avec la vie",
                 r"\b(?:envie d'|veux |voudrais )en finir\b(?! avec)"),
     "Si vous pensez au suicide : appelez le 3114 (prévention du suicide). En cas de danger immédiat : 112."),
)
URGENCE_EXPRESSIONS: tuple[str, ...] = tuple(p for _, patterns, _ in URGENCE_CAS for p in patterns)


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def urgence_text(question: str) -> str | None:
    """Bandeau d'urgence du cas repéré (urgence médicale, violences, sans-abri, suicide), ou None ;
    plusieurs cas : bout à bout."""
    normalized = _normalize(question)
    texts = [text for _, patterns, text in URGENCE_CAS if any(re.search(p, normalized) for p in patterns)]
    return " ".join(texts) or None


def detect_urgence(question: str) -> bool:
    """Vrai si la question contient une expression d'urgence vitale ou sociale."""
    return urgence_text(question) is not None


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


def is_unknown(choice: str) -> bool:
    """Vrai pour « Je ne sais pas » et ses variantes : la réponse n'apporte rien à la recherche."""
    plain = _normalize(choice).strip(" .!?")
    return plain in {"je ne sais pas", "je sais pas", "ne sais pas", "sais pas", "aucune idee", "?", ""}


def parse_questions(items: Any, warnings: list[str]) -> list[ClarifyQuestion]:
    """1 ou 2 questions, chacune avec 2 à 4 choix ; « Je ne sais pas » est ajouté par le code."""
    if not isinstance(items, list) or not items:
        raise ValueError("type « clarification » sans questions")
    if len(items) > MAX_QUESTIONS:
        raise ValueError(f"{len(items)} questions : {MAX_QUESTIONS} au plus")
    questions: list[ClarifyQuestion] = []
    for item in items:
        text = item.get("question") if isinstance(item, dict) else None
        choices = item.get("choix") if isinstance(item, dict) else None
        if not isinstance(text, str) or not text.strip() or not isinstance(choices, list):
            raise ValueError("question de clarification : « question » et « choix » sont obligatoires")
        kept = [c.strip() for c in choices if isinstance(c, str) and c.strip() and not is_unknown(c)]
        if not MIN_CHOICES <= len(kept) <= MAX_CHOICES:
            raise ValueError(f"question de clarification : {MIN_CHOICES} à {MAX_CHOICES} choix attendus")
        if len(text.split()) >= MAX_QUESTION_WORDS:
            warnings.append(f"question de clarification de {len(text.split())} mots")
        questions.append(ClarifyQuestion(text=text.strip(), choices=[*kept, UNKNOWN_CHOICE]))
    return questions


def parse_answer(content: str, allowed: Sequence[str], fallback_source: str,
                 allow_clarification: bool = True) -> Answer:
    """Lit et contrôle la réponse du modèle ; lève ValueError si elle n'a pas la bonne forme.

    Une clarification n'est acceptée que si ``allow_clarification`` est vrai (une seule par conversation).
    """
    data = json.loads(content)
    if not isinstance(data, dict):
        raise ValueError("la réponse n'est pas un objet JSON")
    kind = data.get("type")
    if kind not in ANSWER_TYPES:
        raise ValueError("type doit valoir « reponse », « orientation » ou « clarification »")
    warnings: list[str] = []
    if kind == "clarification":
        if not allow_clarification:
            raise ValueError("tu as déjà posé tes questions : ne pose plus de question, réponds maintenant "
                             "(type « reponse »), pour le cas le plus courant si l'usager ne sait pas")
        questions = parse_questions(data.get("questions"), warnings)
        return Answer(kind=kind, short_answer="", main_source=fallback_source, questions=questions,
                      warnings=warnings)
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
    if answer.delay is not None and not is_deadline(answer.delay.text):
        warnings.append(f"delai sans durée ni échéance (« {answer.delay.text} ») : rubrique retirée")
        answer.delay = None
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


def request_service(chunks: Sequence[Chunk]) -> str | None:
    """Titre du premier service en ligne de demande (téléservice « Demande… ») de la fiche, s'il existe."""
    for chunk in chunks:
        for service in chunk.services:
            title = service.get("titre") if isinstance(service, dict) else None
            if (isinstance(title, str) and service.get("type") == "Téléservice"
                    and "demand" in _normalize(title)):
                return title.strip()
    return None


def add_request_step(answer: Answer, main_id: str, chunks: Sequence[Chunk]) -> Answer:
    """Règle du J13 : si la fiche principale a un service en ligne de demande et qu'aucune étape ne dit
    comment faire la demande, ajoute l'étape « Faites la demande en ligne : … » avec sa source."""
    if answer.kind != "reponse" or answer.main_source != main_id:
        return answer
    service = request_service(chunks)
    if service is None:
        return answer
    if any(root in _normalize(step.text) for step in answer.steps for root in REQUEST_ROOTS):
        return answer
    step = Sourced(text=f"Faites la demande en ligne : « {service} ».", source=main_id)
    answer.steps = [*answer.steps[:MAX_STEPS - 1], step]
    answer.warnings.append("étape « faire la demande » ajoutée par le code (service en ligne de la fiche)")
    return answer


def search_question(question: str, historique: Sequence[Tour]) -> str | None:
    """Question envoyée à la recherche : enrichie des choix de l'usager après une clarification.

    Renvoie None quand la recherche du tour précédent peut être reprise telle quelle (l'usager ne sait pas).
    """
    pending = historique[-1] if historique and historique[-1].kind == "clarification" else None
    if pending is None:
        return question
    kinds = [q.kind for q in pending.answer.questions]
    informative = [c for i, c in enumerate(pending.choices)
                   if not is_unknown(c) and (kinds[i] if i < len(kinds) else "choix") == "choix"]
    if not informative and pending.search is not None:
        return None
    if not informative:
        return pending.question
    # J15 : phrase naturelle (« Comment faire ma carte grise ? Quel véhicule ? Voiture. »), mieux comprise
    # par la reformulation et les embeddings qu'une simple liste de mots.
    asked = {c: pending.answer.questions[i].text for i, c in enumerate(pending.choices)
             if i < len(pending.answer.questions)}
    details = " ".join(f"{asked[c]} {c}." if c in asked else f"{c}." for c in informative)
    return f"{pending.question} {details}"


def _clarification_answers(tour: Tour) -> list[tuple[str, str]]:
    return [(q.text, tour.choices[i] if i < len(tour.choices) else UNKNOWN_CHOICE)
            for i, q in enumerate(tour.answer.questions)]


def _previous_exchanges(historique: Sequence[Tour]) -> list[tuple[str, str]]:
    """Questions et réponses courtes des tours terminés (les 2 derniers), pour la suite de la conversation."""
    done = [t for t in historique if t.kind != "clarification"]
    return [(t.question, t.answer.short_answer or t.answer.orientation or "") for t in done[-2:]]


def load_pivots(fiche_id: str, connect: Callable[[], Any]) -> tuple[list[str], list[str]]:
    """Codes pivot de la fiche (« Où s'adresser », puis « Qui peut m'aider »), lus en base."""
    with connect() as conn:
        row = conn.execute("SELECT pivots_locaux, pivots_aide FROM fiches WHERE id = %s", (fiche_id,)).fetchone()
    return (list(row[0] or []), list(row[1] or [])) if row else ([], [])


def previous_commune(historique: Sequence[Tour]) -> Commune | None:
    """Commune déjà trouvée dans un tour précédent de la conversation (bloc « Où aller »), sinon None."""
    for tour in reversed(historique):
        if tour.answer.ou_aller is not None and tour.answer.ou_aller.commune is not None:
            return tour.answer.ou_aller.commune
    return None


def france_services_block(question: str, commune: str | None, historique: Sequence[Tour],
                          communes_fn: Callable[[str], list[Commune]],
                          guichets_fn: Callable[..., list[Guichet]]) -> OuAller:
    """Orientation (J15) : France Services de la commune si elle est connue (option, question ou tour
    précédent), sinon une simple proposition d'indiquer la commune (pas de question obligatoire)."""
    text = (commune or "").strip() or (commune_in_question(question) or "")
    if text:
        communes, message = resolve_commune(text, communes_fn)
        if len(communes) == 1:
            return find_guichets(communes[0], FRANCE_SERVICES, guichets_fn)
        if len(communes) > 1:
            message = f"Plusieurs communes correspondent à « {text} » : précisez le code postal."
        return OuAller(message=message)
    known = previous_commune(historique)
    if known is not None:
        return find_guichets(known, FRANCE_SERVICES, guichets_fn)
    return OuAller(message=SUGGEST_COMMUNE)


def _commune_clarification(question: ClarifyQuestion, debug: dict[str, Any], urgence: str | None) -> Answer:
    return Answer(kind="clarification", short_answer="", main_source="", urgence=urgence, questions=[question],
                  debug=debug)


def _commune_from_choice(tour: Tour) -> tuple[Commune | None, str]:
    """Commune choisie après une clarification de commune : (commune choisie dans la liste, saisie libre)."""
    question = tour.answer.questions[0] if tour.answer.questions else None
    reply = tour.choices[0].strip() if tour.choices else ""
    if question is None or question.kind not in ("commune", "commune_choix") or is_unknown(reply):
        return None, ""
    if question.kind == "commune_choix":
        if reply in question.choices and question.choices.index(reply) < len(question.values):
            index = question.choices.index(reply)
            name, _, dept = reply.rpartition(" (")
            return Commune(code=question.values[index], nom=name, departement=dept.rstrip(")")), ""
        return None, reply  # réponse libre à la place d'un choix
    return None, reply


def _materials(results: Sequence[SearchResult], connect: Callable[[], Any]) -> list[FicheMaterial]:
    """Chapô et type de chaque fiche ; tous les morceaux des fiches n° 1 et 2 (développées, J15)."""
    with connect() as conn:
        ids = [r.fiche_id for r in results]
        descriptions = load_descriptions(conn, ids)
        types = load_fiche_types(conn, ids)
        chunks = {r.fiche_id: load_fiche_chunks(conn, r.fiche_id) for r in results[:DEVELOPED_FICHES]}
    return [FicheMaterial(result=r, description=descriptions.get(r.fiche_id, ""),
                          chunks=chunks.get(r.fiche_id, []), fiche_type=types.get(r.fiche_id, ""))
            for r in results]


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


def _ou_aller(question: str, answer: Answer, communes: Sequence[Commune], message: str, wanted: bool,
              main_id: str, main_title: str, connect: Callable[[], Any],
              guichets_fn: Callable[..., list[Guichet]],
              pivots_fn: Callable[[str, Callable[[], Any]], tuple[list[str], list[str]]]) -> OuAller | None:
    """Bloc « Où aller » : seulement si une commune est connue et que l'usager demande où aller (ou que la
    réponse a un « Où s'adresser ») ; un message clair si la commune est introuvable."""
    if message and not communes:
        return OuAller(message=message)
    if len(communes) != 1 or not (wanted or answer.where is not None):
        return None
    locaux, aide = pivots_fn(main_id, connect)
    pivot, note = choose_pivot(question, locaux, aide, answer.where.text if answer.where else "", main_title)
    result = find_guichets(communes[0], pivot, guichets_fn)
    result.note = note if result.pivot == pivot else ""
    return result


def answer_question(question: str, *, historique: Sequence[Tour] = (), aidant: bool = False,
                    model: str = config.MODEL_ANSWER,
                    reasoning_effort: str | None = config.ANSWER_REASONING_EFFORT,
                    search_fn: Callable[..., tuple[Reformulation, list[SearchResult]]] = search,
                    chat_fn: Callable[..., ChatResult] = llm.chat_result,
                    connect: Callable[[], Any] = db.connect,
                    commune: str | None = None,
                    communes_fn: Callable[[str], list[Commune]] = trouver_communes,
                    guichets_fn: Callable[..., list[Guichet]] = guichets_competents,
                    pivots_fn: Callable[[str, Callable[[], Any]], tuple[list[str], list[str]]] = load_pivots,
                    on_progress: Callable[[str], None] | None = None,
                    ) -> Answer:
    """Répond à une question à partir des fiches : urgence d'abord, puis recherche et modèle.

    ``historique`` : tours précédents, en mémoire seulement. Au tour qui suit une clarification, ``question``
    est la question d'origine et le dernier tour porte les choix de l'usager ; le modèle doit alors répondre.

    ``commune`` (ou une commune écrite dans la question) : le code ajoute le bloc « Où aller » avec les guichets
    compétents de l'Annuaire. Si l'usager demande où aller sans commune, le code la lui demande (J14).

    ``on_progress`` (J16, API web) : appelé avec « redaction » quand la recherche est finie ; aucun autre effet.
    """
    pending = historique[-1] if historique and historique[-1].kind == "clarification" else None
    asked = sum(len(t.answer.questions) for t in historique if t.kind == "clarification")
    allow_clarification = asked == 0
    urgence = urgence_text(question)
    start = time.perf_counter()
    query = search_question(question, historique)
    if query is None and pending is not None and pending.search is not None:
        reformulation, results = pending.search  # « je ne sais pas » : rien de nouveau, pas de recherche
    else:
        reformulation, results = search_fn(query or question, k=CONTEXT_FICHES, connect=connect)
    search_seconds = time.perf_counter() - start
    if on_progress is not None:
        on_progress("redaction")
    if aidant:
        reformulation = replace(reformulation, pour_un_proche=True)
    contacts = contacts_for(question)
    notices = notices_for(question)
    if not results or reformulation.aucune_pertinente is True:
        answer = _orientation(urgence)
        answer.ou_aller = france_services_block(question, commune, historique, communes_fn, guichets_fn)
        answer.interlocuteurs = contacts
        answer.notices = notices
        answer.debug = {"recherche": (reformulation, list(results))}
        return answer

    # --- Commune de l'usager (J14) : jamais envoyée au modèle, seulement aux API de l'Annuaire.
    where_asked = asks_where(question)
    chosen, commune_text = (_commune_from_choice(pending) if pending else (None, ""))
    declined = bool(pending and pending.answer.questions and pending.answer.questions[0].kind
                    in ("commune", "commune_choix") and not chosen and not commune_text)
    if not declined:
        commune_text = commune_text or (commune or "").strip() or (commune_in_question(question) or "")
    communes: list[Commune] = [chosen] if chosen else []
    commune_message = ("Sans votre commune, je ne peux pas trouver le guichet. Vous pouvez le chercher sur "
                       "https://lannuaire.service-public.gouv.fr/") if declined else ""
    early_debug = {"recherche": (reformulation, list(results))}
    if not chosen and not commune_text and not declined and previous_commune(historique) is not None:
        communes = [previous_commune(historique)]  # commune donnée plus tôt dans la conversation (J15)
    elif not chosen and commune_text:
        communes, commune_message = resolve_commune(commune_text, communes_fn)
        if len(communes) > 1:
            if asked < MAX_QUESTIONS:
                return _commune_clarification(ClarifyQuestion(
                    text=WHICH_COMMUNE_QUESTION, choices=[c.libelle for c in communes] + [UNKNOWN_CHOICE],
                    kind="commune_choix", values=[c.code for c in communes]), early_debug, urgence)
            commune_message = f"Plusieurs communes correspondent à « {commune_text} » : précisez le code postal."
            communes = []
    elif not chosen and not declined and where_asked and asked < MAX_QUESTIONS:
        return _commune_clarification(ClarifyQuestion(text=COMMUNE_QUESTION, choices=[], kind="commune"),
                                      early_debug, urgence)

    materials = _materials(results, connect)
    context: Context = build_context(materials, budget=BUDGET_WORDS)
    main_id = results[0].fiche_id
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message(question, context.text, reformulation.pour_un_proche,
                                                  reformulation.besoin_aidant,
                                                  corrected=reformulation.question_corrigee,
                                                  aided=find_aided_person(question),
                                                  answers=_clarification_answers(pending) if pending else [],
                                                  allow_clarification=allow_clarification,
                                                  previous=_previous_exchanges(historique))},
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
            answer = parse_answer(raw, context.fiche_ids, main_id, allow_clarification=allow_clarification)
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
        "recherche": (reformulation, list(results)),  # pour Tour.search, jamais affiché ni écrit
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
        answer.ou_aller = france_services_block(question, commune, historique, communes_fn, guichets_fn)
        answer.interlocuteurs = contacts
        answer.notices = notices
        answer.debug = debug
        return answer

    answer.urgence = urgence
    answer.interlocuteurs = contacts  # J15 : aussi sur une clarification (Q050)
    answer.notices = notices
    if answer.kind == "clarification":
        answer.debug = debug
        return answer
    if answer.kind == "orientation":  # le modèle juge que les fiches ne répondent pas (J15)
        if NO_FICHE not in (answer.orientation or ""):
            answer.orientation = f"{NO_FICHE} {answer.orientation or ''}".strip()
        answer.ou_aller = france_services_block(question, commune, historique, communes_fn, guichets_fn)
        answer.debug = debug
        return answer
    add_request_step(answer, main_id, materials[0].chunks)
    checked = check_citations(answer, context.blocks, [question, reformulation.question_corrigee])
    ou_aller = _ou_aller(question, answer, communes, commune_message, where_asked or bool(commune),
                         main_id, results[0].titre, connect, guichets_fn, pivots_fn)
    if checked is not answer:  # plus rien de vérifié : orientation générique
        checked.debug = debug
        checked.ou_aller = ou_aller or france_services_block(question, commune, historique, communes_fn,
                                                             guichets_fn)
        checked.interlocuteurs = contacts
        checked.notices = notices
        return checked
    answer.ou_aller = ou_aller

    infos = {m.result.fiche_id: SourceInfo(fiche_id=m.result.fiche_id, title=m.result.titre,
                                           url=m.result.url, date_maj=m.result.date_maj)
             for m in materials}
    answer.sources = {fid: infos[fid] for fid in context.fiche_ids}
    answer.urgence = urgence
    answer.debug = debug
    return answer
