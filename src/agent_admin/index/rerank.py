"""Reclassement des fiches par Mistral Small pour améliorer la pertinence."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from agent_admin import config, llm
from agent_admin.index.models import SearchResult

logger = logging.getLogger(__name__)

RERANK_SYSTEM_PROMPT = """Tu es un expert en démarches administratives françaises.
On te propose une liste de fiches Service-Public pour répondre à une question posée par un particulier.
Classe les fiches de la plus pertinente à la moins pertinente pour cette question.

Consignes :
- Préfère la fiche qui traite **précisément** la situation à une page guide générale ou un résumé.
- Respecte les précisions de la question : majeur/mineur, perte/vol, salarié/fonctionnaire, France par défaut.
- Pour une question posée pour un proche, classer d'abord la fiche de la démarche demandée, pas les fiches générales sur l'âge, le handicap ou l'hébergement de la personne.
- Juge `aucune_pertinente` vrai **seulement** si aucune fiche de la liste ne répond à la question.

Renvoie un objet JSON :
{"classement": ["F…", "F…", …], "aucune_pertinente": false}

Les identifiants de fiches doivent être des identifiants réels de la liste. Pas plus de 10 identifiants.
En cas de doute, classe par ordre de pertinence décroissante."""

RERANK_TIMEOUT = 8  # secondes


def rerank(reformulation: Any, results_top20: list[SearchResult]) -> tuple[list[str], bool | None]:
    """Reclasse les top 20 fiches avec Mistral Small pour améliorer la pertinence.

    Renvoie (classement : liste d'ids triés du plus pertinent au moins pertinent,
    aucune_pertinente : True/False/None).
    """
    if not results_top20:
        return [], None

    # Préparer les fiches pour l'appel
    fiches_text = "\n".join(
        f"- {r.fiche_id}: {r.titre}\n  {r.extraits[0].texte[:300] if r.extraits else ''}"
        for r in results_top20
    )

    # Préparer la question pour le contexte
    question_context = reformulation.question_corrigee
    if reformulation.pour_un_proche:
        question_context += " [question d'aidant]"

    user_message = f"""Question : {question_context}

Fiches proposées :
{fiches_text}

Classe ces fiches. Renvoie un objet JSON valide."""

    try:
        response_text = llm.chat(
            [
                {"role": "system", "content": RERANK_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            model=config.MODEL_SMALL,
            json_mode=True,
            temperature=0.0,
            seed=config.RANDOM_SEED,
        )
        data = json.loads(response_text)

        # Extraire le classement
        classement_raw = data.get("classement", [])
        if not isinstance(classement_raw, list):
            logger.warning("rerank: classement n'est pas une liste")
            return _fallback_ranking(results_top20), None

        # Valider et nettoyer : ne garder que les IDs connus, supprimer les doublons
        valid_ids = {r.fiche_id for r in results_top20}
        classement = []
        seen = set()
        for fid in classement_raw:
            if isinstance(fid, str) and fid in valid_ids and fid not in seen:
                classement.append(fid)
                seen.add(fid)
            elif isinstance(fid, str):
                logger.debug(f"rerank: id {fid} ignoré (inconnu ou doublon)")

        # Compléter avec les fiches manquantes (dans l'ordre d'origine)
        for r in results_top20:
            if r.fiche_id not in seen:
                classement.append(r.fiche_id)
                seen.add(r.fiche_id)

        # Lire aucune_pertinente
        aucune_pertinente = data.get("aucune_pertinente")
        if not isinstance(aucune_pertinente, bool):
            logger.debug("rerank: aucune_pertinente invalide, utilisé None")
            aucune_pertinente = None

        return classement, aucune_pertinente

    except json.JSONDecodeError as e:
        logger.warning(f"rerank: JSON invalide : {e}")
        return _fallback_ranking(results_top20), None
    except TimeoutError:
        logger.warning("rerank: délai dépassé, ordre d'origine utilisé")
        return _fallback_ranking(results_top20), None
    except Exception as e:  # noqa: BLE001
        logger.warning(f"rerank: erreur : {e}")
        return _fallback_ranking(results_top20), None


def _fallback_ranking(results: list[SearchResult]) -> list[str]:
    """Repli : ordre d'origine."""
    return [r.fiche_id for r in results]
