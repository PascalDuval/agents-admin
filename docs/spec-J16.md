# Spec J16 – Module E : API web (FastAPI)

Rédigée le 07/12/2026. À donner à Claude Code avec AGENTS.md et `docs/specifications.md` (interface du palier 1).
Point de départ : J15 – score de bout en bout **94 %** (47/50), prompt C7, Medium, ~6 s par réponse.
**Portée** : l'API qui servira la PWA (J17-J19). Aucune interface graphique au J16, sauf une page d'attente.

## 1. Objectif

Exposer l'agent par HTTP pour la PWA, **sans exposer la clé Mistral**, sans rien conserver après la session, et avec des protections simples contre les abus (le budget Mistral est plafonné à 11 €/mois).

## 2. Dépendances et lancement

- Ajouter `fastapi` et `uvicorn[standard]` (via `uv add`). Pas d'autre framework.
- Fichier `src/agent_admin/web/app.py` (objet `app`), configuration dans `config.py` (variables d'environnement avec valeurs par défaut).
- Lancement local : `uv run uvicorn agent_admin.web.app:app --reload` ; la PWA (J17) sera servie par la même application depuis `web/static/` (pour l'instant une page `index.html` minimale « Bientôt disponible »).

## 3. Points d'entrée

### `GET /api/health`
`{"statut": "ok", "version": "<commit court>", "modele": "<modèle de réponse>"}` en moins de 50 ms, sans appel à Mistral ni à la base. `GET /api/health?complet=1` vérifie aussi la base (requête `SELECT 1`) et renvoie `base: ok|erreur`.

### `POST /api/chat`
Corps JSON :
```json
{"question": "…", "session": "<id ou null>", "aidant": false, "commune": null, "choix": null}
```
- `question` : 1 à 1 000 caractères (sinon 422 avec message clair en français).
- `session` : identifiant renvoyé par le serveur au premier échange (UUID4 généré **par le serveur**, jamais par le client) ; absent → nouvelle session.
- `choix` : réponse(s) de l'usager à une question de clarification (liste de libellés), ou la commune choisie.
- `commune` : facultatif (équivalent de `--commune`).

Réponse **en flux SSE** (`text/event-stream`, par défaut) avec ces évènements :
1. `statut` : `{"etape": "recherche", "message": "Je cherche dans les fiches officielles…"}` dès la réception ;
2. `statut` : `{"etape": "redaction", "message": "Je rédige la réponse…"}` quand la recherche est finie ;
3. `reponse` : l'objet `Answer` complet (`to_dict()`), plus `session`, `texte_a_lire` (version texte simple pour la lecture à voix haute, sans crochets ni liens) et `mentions` (licence DILA, « réponse générée par une IA ») ;
4. `fin`.
En cas d'erreur : évènement `erreur` avec un message pour l'usager (« Le service est momentanément indisponible. Vous pouvez être aidé dans une France Services. ») puis `fin`.

Variante sans flux : `POST /api/chat?flux=0` renvoie directement le JSON de `reponse` (utile pour curl et les tests).

Pourquoi pas les mots au fil de l'eau : la réponse est un JSON validé par le code (sources, chiffres, citations) avant d'être montrée. On envoie donc des messages d'étape pour que l'attente (~6 s) soit rassurante, et la réponse entière quand elle est vérifiée. Le streaming mot à mot pourra être étudié au J20 si l'attente gêne les testeurs.

### `DELETE /api/session/{id}`
Efface la conversation (bouton « Nouvelle question » de la PWA). 204 même si la session n'existe pas.

## 4. Sessions (mémoire seulement)

- Dictionnaire en mémoire `session → (historique: list[Tour], dernière activité)`, protégé par un verrou (requêtes concurrentes).
- Expiration après **30 minutes** sans activité ; au plus **8 tours** par session (au-delà : « Pour une nouvelle question, appuyez sur Nouvelle question ») ; au plus **500 sessions** (les plus anciennes sont supprimées).
- **Rien n'est écrit sur disque** ; un redémarrage du serveur efface tout (c'est voulu).
- Journalisation : seulement l'identifiant de requête, la durée, le type de réponse, les fiches citées, le coût estimé et le code HTTP. **Jamais** le texte de la question, de la réponse, la commune ni l'adresse IP complète.

## 5. Protections

- **Limite de débit** en mémoire par adresse IP : 10 questions par minute et 100 par jour (paramètres) ; au-delà, 429 avec un message clair.
- **Garde-fou budget** : compteur du coût estimé par jour (en mémoire, réinitialisé à minuit) ; au-delà de `BUDGET_JOUR_DOLLARS` (défaut 0,50 $), l'agent répond « Le service a atteint sa limite du jour, revenez demain ou rendez-vous dans une France Services » sans appeler Mistral.
- **CORS** : aucune origine externe autorisée par défaut (la PWA est servie par la même application) ; liste configurable pour le développement.
- Taille du corps limitée (10 Ko) ; questions en texte brut (aucun HTML interprété dans la réponse : la PWA affichera du texte).
- La clé Mistral et `DATABASE_URL` ne quittent jamais le serveur ; `/api/health` n'affiche aucun secret.
- En-têtes de sécurité de base (`X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`) ; la politique CSP complète viendra avec la PWA (J19).

## 6. Code

- `web/app.py` (routes), `web/sessions.py` (stockage mémoire), `web/limits.py` (débit, budget), `web/sse.py` (format des évènements).
- L'appel à `answer_question` (bloquant) passe par un thread (`run_in_threadpool`) pour ne pas bloquer le serveur ; deux évènements de statut nécessitent un rappel de progression : ajouter à `answer_question` un paramètre facultatif `on_progress: Callable[[str], None] | None` appelé après la recherche (aucun changement de comportement sinon).
- Dépendance injectable pour les tests (fonction de réponse simulée).

## 7. Tests (`tests/web/`, aucun appel réseau)

Avec le `TestClient` FastAPI et une fonction de réponse simulée : health (simple et complet simulé) ; chat sans flux ; chat en flux (ordre des évènements statut → statut → reponse → fin) ; erreur de l'agent → évènement `erreur` ; validation (question vide, trop longue, corps trop gros) ; session créée par le serveur, réutilisée, refusée si inconnue (nouvelle session créée), expirée, limite de tours, suppression ; clarification puis `choix` ; limite de débit (429) ; garde-fou budget ; CORS refusé ; aucun fichier écrit ; **aucune question dans les journaux** (caplog) ; `texte_a_lire` sans crochets ni URL.

## 8. Mesure du J16

- Lancer le serveur en local et jouer avec `curl` (commandes notées dans le README) :
  1. Q005 carte d'identité (sans flux puis en flux) ;
  2. une conversation avec clarification (C5 carte grise du J13) ;
  3. A1 du J14 (« Où refaire ma carte d'identité ? J'habite à Nantua. ») ;
  4. Q047 (urgence : numéros en tête) ;
  5. 11 questions en moins d'une minute → la 11e reçoit 429.
- Vérifier que les réponses sont identiques à celles de la CLI pour les mêmes questions, et noter la durée totale vue par le client (objectif : premier évènement < 0,5 s, réponse complète ≈ 6-7 s).
- Coût attendu : < 0,05 $.

## 9. Critères de fin du J16

- Les 5 scénarios du § 8 conformes ; aucun secret ni texte de question dans les journaux.
- `uv run pytest` vert ; README (lancement, exemples curl), AGENTS.md (module E, règles de session et de journalisation) et journal mis à jour.
- Commit et push : « J16 : API web (FastAPI, flux SSE, sessions en mémoire) ».
