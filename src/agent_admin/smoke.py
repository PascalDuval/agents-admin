"""Test de fumée : vérifie que la connexion à l'API Mistral fonctionne.

Lancement : ``uv run python -m agent_admin.smoke``
"""

import sys

from mistralai.client.errors import SDKError

from agent_admin import config, llm


def main() -> int:
    """Envoie un message court à Mistral Small et affiche la réponse."""
    try:
        answer = llm.chat(
            [{"role": "user", "content": "Réponds juste : connexion OK"}],
            model=config.MODEL_SMALL,
        )
    except config.ConfigError as error:
        print(f"Erreur de configuration : {error}", file=sys.stderr)
        return 1
    except SDKError as error:
        print(
            f"L'API Mistral a refusé la requête (code HTTP {error.status_code}) : {error.body}",
            file=sys.stderr,
        )
        return 1
    print(f"Modèle : {config.MODEL_SMALL}")
    print(f"Réponse : {answer}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
