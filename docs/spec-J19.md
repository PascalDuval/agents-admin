# Spec J19 – PWA : installation (manifeste, icônes), service worker, hors-ligne, historique local

Rédigée le 08/12/2026. À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`, `docs/reprise/maquette_pwa.md`,
`docs/specifications.md` (« Interface du palier 1 ») et `docs/spec-J18.md`.
Point de départ : J18 – écrans 1, 2 et 3 (checklist, partage, PDF), 8/8 essais sur Android, Lighthouse 100,
`web/static/` ≈ 57 Ko ; l'état des cases est en mémoire (`state.checked` dans `app.js`) ; le test
`test_client_side_timeout_and_no_local_storage_at_j17` interdit encore `localStorage`.
**Portée J19** : l'appli s'installe sur l'écran d'accueil du téléphone, s'ouvre sans réseau et garde les dernières
réponses et checklists **sur le téléphone seulement**. « Utile ? », « Signaler une erreur » et secours vocal au J20 ;
mise en ligne HTTPS au J25.

## 1. Principes (inchangés)

- HTML, CSS, JavaScript simples dans `src/agent_admin/web/static/`, **sans framework, sans dépendance nouvelle**
  dans `pyproject.toml`, sans étape de compilation. Poids total **< 100 Ko hors icônes**.
- Texte ≥ 18 px, zones tactiles ≥ 48 px, RGAA, rien porté par la seule couleur, mention « Vous parlez à une IA »
  sur chaque écran, `textContent` uniquement.
- **Rien de nouveau ne part vers le serveur** : l'historique vit dans le navigateur du téléphone. Le serveur ne
  conserve toujours aucune question ni réponse. Aucun appel Mistral pour développer (démo + `tests/fixtures/web/`).
- CSP : garder `default-src 'self'` ; ajouter seulement si nécessaire `manifest-src 'self'` et `worker-src 'self'`.

## 2. Manifeste et icônes

- `static/manifest.webmanifest` (le type MIME `application/manifest+json` est déjà fixé dans `web/app.py`) :
  `name` « Mes démarches », `short_name` « Mes démarches », `description` (mention : réponses d'une IA à partir des
  fiches officielles de Service-Public.gouv.fr), `lang` « fr », `start_url` « / », `scope` « / »,
  `display` « standalone », `theme_color` `#1d3f8c` (déjà dans `index.html`), `background_color` blanc, icônes.
- Icônes PNG : 192×192 et 512×512 (`purpose: "any"`), plus une 512×512 `maskable` (motif dans la zone sûre :
  cercle central de 80 %), et `apple-touch-icon` 180×180 ; favicon (`favicon.ico` ou PNG 32×32) pour supprimer le
  404 relevé au J17. Dessin simple, lisible en petit : fond bleu `#1d3f8c`, symbole blanc (ex. document coché),
  **pas de texte, pas de logo officiel** (ni Marianne, ni logo Service-Public).
- Génération : un petit script Python commité dans `scripts/icones.py`, lancé une fois avec
  `uv run --with pillow python scripts/icones.py` (Pillow utilisé ponctuellement, **pas ajouté au projet**) ; les
  PNG produits sont commités dans `static/icons/`.
- `index.html` et `conditions.html` : `<link rel="manifest">`, `<link rel="icon">`, `<link rel="apple-touch-icon">`.

## 3. Service worker (`static/sw.js`, servi à la racine `/sw.js`)

- Enregistré par `app.js` après le chargement (`navigator.serviceWorker.register("/sw.js")`), seulement si
  `serviceWorker` existe ; aucune erreur visible sinon.
- **Pré-cache** à l'installation : `/`, `index.html`, `app.css`, `app.js`, `conditions.html`,
  `manifest.webmanifest`, les icônes. Nom de cache versionné (`mes-demarches-v1`) ; à l'activation, supprimer les
  anciens caches ; `skipWaiting()` + `clients.claim()`.
- **Stratégie** (fichiers légers, on privilégie la fraîcheur) : pour les fichiers de l'appli, **réseau d'abord**,
  mise à jour du cache, repli sur le cache si pas de réseau (délai réseau max 4 s, puis cache) ; navigation hors
  ligne → `index.html` en cache.
- **Jamais de cache pour `/api/*`** (questions et réponses ne passent pas par le cache du service worker) : ces
  requêtes ne sont pas interceptées.
- `web/app.py` : `Cache-Control: no-cache` sur `/sw.js` (pour que les mises à jour arrivent) ; en-têtes de sécurité
  inchangés. Vérifier que la démo (`create_demo_app`) sert aussi `sw.js` et le manifeste.

## 4. Hors-ligne

- Bandeau discret en haut quand `navigator.onLine` est faux (évènements `online` / `offline`), avec texte et
  icône : « Pas de connexion. Vous pouvez relire vos dernières réponses. » (`role="status"`).
- Hors ligne : bouton micro masqué (la reconnaissance vocale de Chrome a besoin d'internet), champ texte laissé
  visible ; « Envoyer » affiche le message réseau existant + un lien « Voir mes dernières réponses ».
- « Écouter » reste disponible (la voix française du téléphone marche souvent hors ligne ; sinon message simple).
- « Appeler » (`tel:`) marche hors ligne ; « Itinéraire » ouvre l'appli de cartes (elle gère seule le hors-ligne).
- Partage (SMS) et PDF depuis l'historique : doivent marcher hors ligne (tout est déjà sur le téléphone).

## 5. Historique local (« Mes dernières réponses »)

- Stockage : `localStorage`, une seule clé `mes-demarches.historique.v1` (JSON), **10 réponses au plus** (les plus
  anciennes partent d'abord) et **suppression automatique après 30 jours**. Erreurs de stockage (quota, navigation
  privée) attrapées : l'appli marche alors sans historique.
- Enregistré : les réponses de type `reponse` et les `orientation` avec contenu ; **jamais** les clarifications en
  cours, les erreurs, l'identifiant de session, ni la commune saisie seule. Pour chaque entrée : `id`, date, la
  réponse JSON telle que reçue (sans `session`), la question posée, le mode aidant, l'état des cases.
- Les cases cochées de la checklist sont enregistrées à chaque clic (et retrouvées en rouvrant la réponse).
- Accueil : section **« Mes dernières réponses »** sous les tuiles (masquée si vide) : pour chaque entrée, titre de
  la fiche + date (« 08/12 ») + « 2 sur 5 faits » si checklist ; un bouton par entrée (≥ 48 px).
- Ouvrir une entrée : écran 2 avec la réponse et un bandeau « Réponse du JJ/MM/AAAA : les règles peuvent avoir
  changé, vérifiez la fiche officielle. » ; « Ma checklist », « Envoyer à quelqu'un », PDF disponibles. Pas de
  suite de conversation (la session serveur a expiré) : « Nouvelle question » seulement.
- **« Effacer mon historique »** sous la liste, avec confirmation **dans la page** (pas de `confirm()` du
  navigateur) : « Effacer vos 10 réponses de ce téléphone ? Oui, effacer · Annuler ». Supprimer aussi une seule
  entrée (bouton « Supprimer » par entrée, `aria-label` explicite).
- `conditions.html` : ajouter deux phrases simples : les dernières réponses restent seulement sur ce téléphone,
  30 jours au plus, et peuvent être effacées à tout moment (téléphone partagé : penser à effacer).
- Mettre à jour le test `test_client_side_timeout_and_no_local_storage_at_j17` : `localStorage` autorisé, mais
  uniquement via le petit module d'historique (une seule clé) ; `indexedDB` toujours absent.

## 6. Installation sur le Honor (contexte sécurisé)

Le service worker et l'installation exigent HTTPS ou `localhost`. Sur le téléphone par le Wi-Fi, l'option
`chrome://flags` « Insecure origins treated as secure » (déjà utilisée aux J17 et J18) doit couvrir le service
worker. Essayer dans l'ordre :
1. Menu Chrome (⋮) → **« Installer l'application »** ; l'icône apparaît, l'appli s'ouvre en plein écran.
2. Si Chrome ne propose que « Ajouter à l'écran d'accueil » (raccourci), le noter : l'installation complète sera
   revérifiée au J25 en HTTPS. Ne pas installer de tunnel ni de certificat pour forcer le J19.
Rappel du J18 : **couper les données mobiles** du Honor pendant l'essai (sinon `ERR_ADDRESS_UNREACHABLE`), démo
visible du téléphone par `uv run uvicorn agent_admin.web.demo:create_demo_app --factory --host 0.0.0.0 --port 8000`.

## 7. Tests

- Python (`tests/web/test_pwa.py`) : manifeste servi avec le bon type et champs obligatoires ; icônes 192 et 512
  présentes (taille lue dans l'en-tête PNG, sans Pillow) ; `/sw.js` servi en `text/javascript` avec
  `Cache-Control: no-cache` ; `sw.js` ne mentionne `/api/` que pour l'exclure ; liens manifeste et icônes dans
  `index.html` ; poids < 100 Ko hors icônes ; CSP toujours sans origine externe.
- JavaScript (`tests/web/test_app.html`, Chrome sans fenêtre) : module d'historique (ajout, limite 10, purge
  30 jours, sans `session`, pas de clarification, état des cases, effacement, `localStorage` indisponible → pas
  d'erreur) ; rendu de la liste « Mes dernières réponses » ; bandeau « Réponse du … » ; bandeau hors-ligne.
- Service worker : vérification manuelle dans Chrome PC (DevTools → Application : manifeste sans erreur, service
  worker « activated », cache rempli ; Network « Offline » puis recharger : l'appli s'affiche).
- `uv run pytest` vert (430 réussis + nouveaux).

## 8. Mesure du J19 (téléphone Android de Pascal)

Démo gratuite pour tout, sauf le point 3.
1. Chrome PC, DevTools → Application : manifeste sans erreur ni avertissement bloquant, icônes visibles, service
   worker actif.
2. Honor : installation (§ 6) ; l'icône « Mes démarches » est sur l'écran d'accueil ; l'appli s'ouvre sans barre
   d'adresse (sinon, noter « raccourci seulement »).
3. Vraie appli : poser une question (ex. renouvellement de carte d'identité), ouvrir « Ma checklist », cocher
   1 case ; fermer complètement l'appli et la rouvrir : la réponse est dans « Mes dernières réponses », la case est
   toujours cochée.
4. **Mode avion** : ouvrir l'appli depuis l'icône → l'accueil s'affiche avec le bandeau « Pas de connexion », le
   micro est masqué, la réponse du point 3 s'ouvre avec sa checklist.
5. En mode avion : « Envoyer à quelqu'un » par SMS prépare le message ; « Télécharger en PDF » marche.
6. En mode avion : écrire une question et « Envoyer » → message simple + lien vers les dernières réponses.
7. « Effacer mon historique » → confirmation dans la page → liste vide ; fermer et rouvrir : toujours vide.
8. Lighthouse Accessibilité ≥ 95 sur l'accueil avec historique (navigation privée sur `localhost`, cf. README) ;
   4G lente : accueil < 3 s au premier chargement ; TalkBack lit la liste des dernières réponses.
Coût attendu : < 0,02 $ (une ou deux questions en vraie appli).

## 9. Critères de fin du J19

- Les 8 points du § 8 conformes (ou « raccourci seulement » au point 2, noté et reporté au J25), captures dans
  `docs/captures/J19/` sans donnée personnelle.
- `uv run pytest` vert, tests JavaScript OK ; README (installation, hors-ligne, historique, effacement),
  AGENTS.md (règles : historique local seulement, jamais d'`/api/` en cache), `docs/reprise/journal_sessions.md`,
  `docs/reprise/planning.md` (J19 ✅) et `docs/REPRISE.md` (état, prochaine séance J20) mis à jour.
- Après l'essai : retirer la règle de pare-feu, remettre l'option Chrome sur Disabled, rallumer les données mobiles
  (sauf si le J20 suit le lendemain).
- Commit et push : « J19 : PWA – installation, hors-ligne, historique local ».
