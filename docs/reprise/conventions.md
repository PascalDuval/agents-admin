# Conventions du projet

## Annotation du jeu de test (`evals/questions.jsonl`)

Ne jamais modifier `evals/questions.jsonl` sans demande explicite de Pascal (règle d'AGENTS.md).

Format d'annotation utilisé au J7 (tableau Markdown à 7 colonnes, converti ensuite en JSONL par Claude Code) : n°, question telle qu'un usager la poserait, type (normale / aidant / fautes / hors périmètre), fiche(s) attendue(s) avec le chapitre utile entre parenthèses, fiches acceptables, réponse attendue en une phrase, remarque.

Règles :
1. **« En France » par défaut.** On n'annote l'onglet « À l'étranger » que si la question le mentionne.
2. **Fiches à zones** (Alsace-Moselle, Dom, Mayotte, Île-de-France) : cas général par défaut.
3. **Cas le plus courant** par défaut quand la fiche a plusieurs situations.
4. **Chapitre utile** noté entre parenthèses après l'identifiant de fiche, ex. `F38581 (Aides financières)`.
5. **Réponse attendue vérifiable** : elle contient un élément précis (délai, organisme, pièce, condition), pas une intro de fiche.
6. **Montants revalorisés chaque année** : les éviter, ou le signaler dans la remarque.
7. Questions hors périmètre (à partir du J8) : noter le comportement attendu (« orienter vers… », « ne pas répondre sur le fond »).

## Comportements attendus de l'agent (à coder au J11-J13)

- Toujours citer une fiche (URL + date de mise à jour). Sans fiche pertinente : le dire et orienter.
- Information, pas conseil juridique ; litige, urgence, question juridique pointue → orienter vers un humain.
- Aucun montant, délai ou date sans source.
- Question large (ex. « quelles aides pour mon père de 85 ans ? ») : une piste principale en détail (Apa) + 2 ou 3 pistes complémentaires au plus, chacune sourcée.
- Mode aidant : parler de la personne aidée (« votre père ») ; si l'aidant dit travailler, proposer le congé de proche aidant (F16920).
- Au plus 2 questions de clarification.
- Ton sobre et bienveillant pour les questions de décès.
- Montants : renvoyer vers le simulateur officiel plutôt que calculer.

## Code (rappel d'AGENTS.md)

- Client Mistral unique dans `src/agent_admin/llm.py`, toujours simulé (mock) dans les tests ; aucun appel réseau dans `uv run pytest`, tests réels marqués `integration`.
- Alias de modèles : `mistral-large-latest` (réponse), `mistral-small-latest` (reformulation, tâches simples), `mistral-embed` (1024 dimensions).
- Aucune donnée personnelle persistée. Mention de licence DILA dans l'appli.
- Interface : texte ≥ 18 px, cibles ≥ 48 px, RGAA, pas de framework lourd.
- Secrets uniquement dans `.env` (jamais commité, jamais affiché). Ne jamais imprimer `DATABASE_URL` en entier.
