"""Configuration de l'agent : noms de modèles Mistral et lecture du fichier .env.

La clé API est lue à la demande (``config.MISTRAL_API_KEY`` ou ``get_api_key()``),
pour que l'import de ce module ne plante pas quand la clé n'est pas encore définie
(tests unitaires, CI).
"""

import os

from dotenv import load_dotenv

# Charge .env depuis la racine du projet ; n'écrase pas les variables déjà définies.
load_dotenv()

# Identifiants des modèles (alias « latest »). Résolus le 05/12/2026 via l'API (models.list) :
# mistral-large-latest -> mistral-large-4-0 ; mistral-small-latest -> mistral-small-2603 ;
# mistral-embed -> mistral-embed-2312.
MODEL_LARGE: str = "mistral-large-latest"
MODEL_SMALL: str = "mistral-small-latest"
MODEL_EMBED: str = "mistral-embed"
# Modèle des réponses de l'agent (mesuré au J11 : Medium 3.5 sans réflexion, 10/10 JSON valides).
MODEL_ANSWER: str = "mistral-medium-latest"
ANSWER_REASONING_EFFORT: str = "none"
# Graine fixe des appels Mistral Small (reformulation, reclassement) : mêmes mots-clés à question identique (J15).
RANDOM_SEED: int = 42

# Tarifs en dollars par million de tokens (entrée, sortie). Large : page mistral.ai/pricing (vérifiée
# le 05/12/2026). Small et embedding : non vérifiés, valeurs indicatives à confirmer.
PRICE_LARGE_IN: float = 0.5
PRICE_LARGE_OUT: float = 1.5
PRICE_SMALL_IN: float = 0.1
PRICE_SMALL_OUT: float = 0.3
PRICE_EMBED: float = 0.1

def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    return int(value) if value else default


def _env_float(name: str, default: float) -> float:
    value = os.environ.get(name, "").strip()
    return float(value.replace(",", ".")) if value else default


def _env_list(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


# API web (module E, J16) : valeurs par défaut, modifiables par variables d'environnement.
WEB_RATE_PER_MINUTE: int = _env_int("WEB_RATE_PER_MINUTE", 10)  # questions par minute et par adresse IP
WEB_RATE_PER_DAY: int = _env_int("WEB_RATE_PER_DAY", 100)  # questions par jour et par adresse IP
BUDGET_JOUR_DOLLARS: float = _env_float("BUDGET_JOUR_DOLLARS", 0.50)  # coût estimé maximal par jour
SESSION_TTL_MINUTES: int = _env_int("SESSION_TTL_MINUTES", 30)  # expiration sans activité
SESSION_MAX_TOURS: int = _env_int("SESSION_MAX_TOURS", 8)  # tours par session
SESSION_MAX: int = _env_int("SESSION_MAX", 500)  # sessions gardées en mémoire
WEB_MAX_BODY_BYTES: int = _env_int("WEB_MAX_BODY_BYTES", 10 * 1024)  # taille maximale du corps d'une requête
WEB_CORS_ORIGINS: list[str] = _env_list("WEB_CORS_ORIGINS")  # vide : aucune origine externe autorisée
# J25 : derrière le proxy de Koyeb, l'IP du visiteur est la dernière entrée de X-Forwarded-For (web/limits.py,
# client_ip). Faux par défaut (en local, l'en-tête serait inventé par le client) ; « 1 » sur Koyeb seulement.
TRUST_PROXY_HEADERS: bool = os.environ.get("TRUST_PROXY_HEADERS", "").strip().lower() in ("1", "true", "oui")

# Mise à jour quotidienne des fiches (J21) : au-delà, arrêt avant de dépenser (relance à la main avec --force).
MAJ_PLAFOND_DOLLARS: float = _env_float("MAJ_PLAFOND_DOLLARS", 0.30)

API_KEY_ENV_VAR: str = "MISTRAL_API_KEY"
_PLACEHOLDER_VALUES: frozenset[str] = frozenset({"", "a_remplir"})


class ConfigError(RuntimeError):
    """Erreur de configuration (variable d'environnement manquante ou invalide)."""


def get_api_key() -> str:
    """Renvoie la clé API Mistral, ou lève ConfigError si elle est absente."""
    key = os.environ.get(API_KEY_ENV_VAR, "").strip()
    if key in _PLACEHOLDER_VALUES:
        raise ConfigError(
            f"La clé API Mistral est introuvable : définissez la variable {API_KEY_ENV_VAR} "
            "dans le fichier .env à la racine du projet (voir .env.example)."
        )
    return key


def __getattr__(name: str) -> str:
    """Expose MISTRAL_API_KEY comme attribut du module, lu au moment de l'accès."""
    if name == API_KEY_ENV_VAR:
        return get_api_key()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
