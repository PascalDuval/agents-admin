# Spec module F – Évaluation de la recherche (J9)

Rédigée le 03/12/2026. À donner à Claude Code avec AGENTS.md. Portée : **évaluer la recherche** (module B). L'évaluation des réponses de l'agent (bonne fiche citée, orientation) sera ajoutée au J15 dans le même module.

## 1. Objectif

Répondre à une question, en une commande : **pour combien de questions du jeu de test la bonne fiche est-elle dans les 5 premiers résultats de `search()` ?** Produire un rapport lisible qui liste les échecs, pour guider le J10, et garder chaque résultat pour comparer les versions.

## 2. Entrées

- `evals/questions.jsonl` (lecture seule, ne jamais le modifier). Champs utilisés : `id`, `question`, `theme`, `type` (`normal`, `aidant`, `fautes`, `hors_perimetre`), `fiches_attendues`, `fiches_acceptables`, `comportement_attendu` (`repondre` ou `orienter`). Champs facultatifs à tolérer : `chapitre`, `reponse_attendue`, tout champ inconnu.
- La fonction existante `agent_admin.index.search.search(question, k)` → `(Reformulation, list[SearchResult])`. Ne pas la modifier dans ce module.

## 3. Structure

```
src/agent_admin/evals/
  __init__.py
  __main__.py      # CLI : python -m agent_admin.evals ...
  dataset.py       # lecture + validation de questions.jsonl
  retrieval.py     # exécution et calcul des métriques
  report.py        # rapport Markdown + JSON
tests/evals/       # tests unitaires, search simulée, aucun appel réseau
evals/rapports/    # sorties (versionnées : utiles pour suivre la progression)
```

## 4. Validation du jeu (`dataset.py`)

Commande `python -m agent_admin.evals check` :
- chaque ligne est du JSON valide, `id` unique au format `Q\d{3}` ;
- `type` dans la liste ci-dessus ; `comportement_attendu` dans `repondre`/`orienter` (absent = `repondre`) ;
- si `comportement_attendu == "repondre"` : au moins une fiche attendue ;
- toutes les fiches (attendues et acceptables) existent dans `data/processed/fiches.jsonl` ;
- affiche un résumé : nombre de questions par type et par thème, avertissements (réponse attendue vide, fiche attendue aussi listée en acceptable…).
Code retour 1 si une erreur bloquante est trouvée. Ne fait aucun appel à Mistral ni à la base.

## 5. Évaluation (`retrieval.py`)

Commande `python -m agent_admin.evals retrieval [--k 5] [--ids Q001,Q007] [--limit N] [--label "texte libre"]`.

Pour chaque question avec `comportement_attendu == "repondre"` :
- appeler `search(question, k=k)` ; en cas d'erreur réseau, 3 essais avec attente progressive, puis noter la question en `erreur` et continuer ;
- noter : rang de la première fiche attendue (1 à k, ou absent), rang de la première fiche attendue **ou** acceptable, les k fiches obtenues (id + titre), la reformulation (question corrigée, requête), la durée.

Métriques (globales, puis par `type` et par `theme`) :
- **top5_attendue** : % de questions dont une fiche attendue est dans le top k. **C'est le score principal** (objectif J10 : environ 85 %, objectif final 90 %).
- **top5_acceptable** : idem avec attendues + acceptables.
- **top1** : % dont une fiche attendue est 1re.
- **MRR** : moyenne de 1/rang (0 si absente).
- nombre d'erreurs et durée moyenne.

Les questions `orienter` (hors périmètre) ne comptent pas dans le score. Les lancer quand même et noter le titre de la 1re fiche trouvée : cela servira au J12 et au J15 (le seuil « aucune fiche pertinente »).

Coût : chaque question fait 1 appel Mistral Small et 1 embedding, soit environ 0,01 € pour 50 questions. L'afficher en fin d'exécution (estimation à partir du nombre d'appels, pas de facturation réelle).

## 6. Rapport (`report.py`)

À chaque exécution, écrire dans `evals/rapports/` :
- `AAAA-MM-JJ_HHMM_retrieval.json` : tous les résultats bruts (pour comparer sans rappeler l'API) ;
- `AAAA-MM-JJ_HHMM_retrieval.md` contenant :
  1. en-tête : date, label, k, nombre de questions, commit git court (`git rev-parse --short HEAD` s'il est disponible, sinon « inconnu ») ;
  2. tableau des métriques global, par type, par thème ;
  3. **liste des échecs** (fiche attendue absente du top k) : question, question corrigée, requête de recherche, fiches attendues avec leur titre, les k fiches obtenues avec leur titre ;
  4. réussites « limites » : fiche attendue absente mais fiche acceptable présente ;
  5. questions hors périmètre : 1re fiche trouvée ;
  6. **comparaison avec le rapport précédent**, s'il existe : écart de score et liste des questions qui passent ou échouent désormais.

Commande `python -m agent_admin.evals report <fichier.json>` : régénère le Markdown à partir d'un JSON existant, sans appel à l'API.

Afficher aussi un résumé court dans le terminal (score principal, nombre d'échecs, chemin du rapport). Ne jamais afficher `DATABASE_URL` ni la clé API.

## 7. Tests (`tests/evals/`)

Sans réseau, avec `search` simulée (injection de dépendance : passer la fonction de recherche en paramètre, comme `search()` le fait pour `reformulate_fn`) :
- validation : id en double, type inconnu, fiche inexistante, question `repondre` sans fiche attendue ;
- métriques sur un mini-jeu de 4 questions dont on connaît le résultat : top5, top1, MRR, ventilation par type ;
- hors périmètre exclu du score ;
- une erreur de recherche est notée et n'arrête pas l'évaluation ;
- comparaison entre deux rapports JSON ;
- génération du Markdown à partir d'un JSON (vérifier la présence des sections).
Un test `integration` (marqueur existant) lance `retrieval --ids Q001` sur la vraie base.

## 8. Critères de fin du J9

- `uv run pytest` vert, `check` sans erreur sur les 50 questions.
- Premier rapport complet dans `evals/rapports/`, commité.
- README (section module F) mis à jour avec les commandes.
- Noter le score dans le journal (`docs/reprise/journal_sessions.md`) et me donner les échecs pour préparer le J10.

## 9. Hors portée

Pas de modification de la recherche (c'est le J10), pas d'évaluation des réponses générées (J15), pas d'interface graphique.
