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
