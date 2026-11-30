# Agent administratif – Palier 1

Agent conversationnel qui répond aux questions des particuliers sur les démarches
administratives françaises, en citant les fiches officielles de Service-Public.gouv.fr.

Voir [AGENTS.md](AGENTS.md) pour la stack, la structure et les conventions.

```
uv sync                                  # installer les dépendances
uv run pytest                            # lancer les tests
uv run python -m agent_admin.smoke       # vérifier la connexion à l'API Mistral
```
