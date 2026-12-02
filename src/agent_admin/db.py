"""Connexion à PostgreSQL (+ pgvector) à partir de la variable DATABASE_URL.

La chaîne de connexion contient un mot de passe : elle n'est jamais affichée.
Utiliser ``masked_url()`` pour l'afficher sans secret.
"""

import os
from urllib.parse import urlsplit

import psycopg
from pgvector.psycopg import register_vector

from agent_admin.config import ConfigError  # l'import de config charge le fichier .env

DATABASE_URL_ENV_VAR: str = "DATABASE_URL"
_PLACEHOLDER_VALUES: frozenset[str] = frozenset({"", "a_remplir"})


def get_database_url() -> str:
    """Renvoie DATABASE_URL, ou lève ConfigError si elle est absente."""
    url = os.environ.get(DATABASE_URL_ENV_VAR, "").strip()
    if url in _PLACEHOLDER_VALUES:
        raise ConfigError(
            "La chaîne de connexion à la base est introuvable : définissez la variable "
            f"{DATABASE_URL_ENV_VAR} dans le fichier .env à la racine du projet (voir .env.example)."
        )
    return url


def masked_url(url: str | None = None) -> str:
    """Renvoie l'hôte et la base de la chaîne de connexion, sans identifiants."""
    parts = urlsplit(url if url is not None else get_database_url())
    return f"{parts.scheme}://***@{parts.hostname or '?'}{parts.path}"


def connect(*, with_vector: bool = True) -> psycopg.Connection:
    """Ouvre une connexion et enregistre le type ``vector`` si demandé.

    ``with_vector=False`` sert avant la création de l'extension (commande ``init``).
    """
    conn = psycopg.connect(get_database_url())
    if with_vector:
        register_vector(conn)
    return conn
