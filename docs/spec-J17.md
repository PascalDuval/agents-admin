# Spec J17 – PWA mobile : écrans accueil et réponse, voix

Rédigée le 07/12/2026. À donner à Claude Code avec AGENTS.md, `docs/reprise/maquette_pwa.md`, `docs/specifications.md` (« Interface du palier 1 ») et `docs/spec-J16.md`.
Point de départ : J16 – API `/api/chat` en flux SSE, sessions en mémoire, protections.
**Portée J17** : écrans 1 (Choisir) et 2 (Comprendre), saisie et lecture vocales. Checklist, partage et PDF au J18 ; installation et hors-ligne au J19 ; boutons de retour au J20.

## 1. Principes (rappel de la spec produit)

- Public prioritaire : personnes peu à l'aise avec le numérique et aidants, sur **téléphone Android**, parfois ancien, parfois en 4G faible.
- **Pas de framework** : HTML, CSS et JavaScript simples dans `src/agent_admin/web/static/` (`index.html`, `app.css`, `app.js`), servis par FastAPI. Pas d'étape de compilation, pas de Node obligatoire. Poids total de la page < 100 Ko (hors icônes).
- Texte ≥ **18 px** (corps 20 px conseillé), zones tactiles ≥ **48 px**, contrastes conformes RGAA (≥ 4,5:1), aucune information portée par la seule couleur, **2 niveaux de navigation au plus**, police système.
- Mention « Vous parlez à une IA » et lien « Conditions d'utilisation » (page provisoire, contenu au J24) sur chaque écran.
- Tout le texte affiché vient de l'API en **texte** (jamais injecté comme HTML : `textContent`, pas `innerHTML`).

## 2. Écran 1 – Choisir (accueil)

- En-tête : « Mes démarches » ; interrupteur **« J'aide quelqu'un »** (envoie `aidant: true`) avec un libellé clair et son état lisible (« Oui » / « Non »), pas seulement une couleur.
- Titre : « Que voulez-vous faire ? »
- **Gros bouton micro** « Appuyez pour parler » (l'élément le plus visible, ≥ 96 px).
- **6 tuiles** : Je déménage · J'ai perdu mon emploi · Mes papiers · La Caf · Je m'occupe d'un proche · Autre sujet. Une tuile ouvre une courte liste de **3 ou 4 questions fréquentes** sur le thème (boutons) + « Poser ma propre question » ; « Je m'occupe d'un proche » active aussi le mode aidant. Les questions proposées sont des formulations simples (en prendre l'inspiration dans le jeu de test, sans le recopier).
- En bas : champ « Écrire ma question » + bouton « Envoyer » (≥ 48 px), touche Entrée.
- Pied : « Vous parlez à une IA · Conditions d'utilisation ».

## 3. Écran 2 – Comprendre (réponse)

- Bulle avec la question posée.
- Pendant l'attente : les messages de `statut` du flux (« Je cherche dans les fiches officielles… », « Je rédige la réponse… ») dans une zone `aria-live="polite"`, avec une animation discrète (désactivée si `prefers-reduced-motion`).
- Réponse :
  - bandeau d'**urgence** en tête s'il existe (fond contrasté + icône + texte, numéros en lien `tel:` cliquable) ;
  - **réponse courte en gras** ;
  - bouton **« Écouter »** toujours visible (lecture de `texte_a_lire`) ; il devient « Arrêter » pendant la lecture ;
  - **étapes numérotées** (3 à 5) ;
  - **« Plus de détails »** replié (`<details>`) : pièces, coût, délai, à savoir, autres pistes ;
  - bloc **« Où aller »** s'il existe (nom, adresse, téléphone en lien `tel:`, horaires, lien vers l'annuaire) ;
  - **« Source : [titre de la fiche] — mise à jour le JJ/MM/AAAA »** avec lien vers service-public.gouv.fr (nouvel onglet) ; mentions (DILA, IA) en petit mais lisible (≥ 16 px).
- **Clarification** : la question de l'agent en gros, ses choix en **gros boutons** (un par ligne) ; pour la commune, un champ texte + bouton. Le choix est renvoyé avec `session` et `choix`.
- **Orientation** : même présentation, sans étapes si l'agent n'en donne pas.
- Boutons du bas : **« Nouvelle question »** (efface la session via `DELETE /api/session/{id}` et revient à l'accueil). Emplacements prévus mais **désactivés et masqués** pour plus tard : « Ma checklist », « Envoyer à quelqu'un » (J18), « Utile ? Oui / Non », « Signaler une erreur » (J20).
- Erreurs : 429, budget atteint, service indisponible, pas de réseau → message simple en français + « Réessayer » ; jamais de code technique à l'écran.

## 4. Flux SSE côté navigateur

`EventSource` ne permet pas le POST : lire le flux avec `fetch()` + `ReadableStream`, découper les évènements (`event:` / `data:`), gérer `statut`, `reponse`, `erreur`, `fin`. Délai maximal côté client : 45 s, puis message « La réponse tarde, réessayez ». Garder `session` en mémoire JavaScript (pas de `localStorage` au J17 ; l'historique local viendra au J19).

## 5. Voix

- **Saisie vocale** : Web Speech API (`SpeechRecognition` / `webkitSpeechRecognition`), `lang = "fr-FR"`, résultats intermédiaires affichés dans le champ ; à la fin, la question est envoyée **après** que l'usager l'a vue (bouton « Envoyer » mis en avant, ou envoi automatique après 1,5 s sans parole, au choix, à justifier). Autorisation du micro expliquée simplement en cas de refus.
- **Lecture** : `speechSynthesis`, voix française si disponible (`fr-FR`), débit légèrement ralenti (0,9).
- **Si la reconnaissance vocale n'existe pas** (navigateur non compatible) : masquer le bouton micro et mettre le champ texte en avant. Le secours Voxtral (transcription côté serveur) est **reporté au J20**, seulement si les testeurs en ont besoin.
- Le micro et la lecture exigent un contexte sécurisé : `localhost` ou HTTPS (voir § 7).

## 6. Accessibilité (RGAA, vérifications du J17)

Structure de titres correcte, `lang="fr"`, libellés sur tous les boutons et champs, ordre de tabulation logique, focus visible (contour épais), focus déplacé sur la réponse quand elle arrive, zone `aria-live` pour les statuts, `<details>` utilisable au clavier, zoom du navigateur jusqu'à 200 % sans perte, pas de texte dans des images. Contrôle avec **Lighthouse (Chrome) → Accessibilité ≥ 95** et un passage rapide avec TalkBack (lecteur d'écran Android) sur l'écran réponse.

## 7. Essai sur un vrai téléphone Android

Le micro ne fonctionne qu'en HTTPS ou sur `localhost`. Deux solutions sans frais, à documenter dans le README :
1. **Câble USB** : activer le débogage USB sur le téléphone, puis dans Chrome sur le PC `chrome://inspect` → « Port forwarding » `8000 → localhost:8000` ; sur le téléphone, ouvrir `http://localhost:8000` (contexte sécurisé).
2. Sinon, un tunnel HTTPS gratuit temporaire (ex. `cloudflared tunnel --url http://localhost:8000`) : **à fermer après l'essai** (l'API est publique tant qu'il tourne ; la limite de débit et le garde-fou budget restent actifs).

## 8. Tests

- Python (`tests/web/`) : la page d'accueil est servie (200, `lang="fr"`, mention IA, champ, bouton micro, 6 tuiles), les fichiers statiques ont le bon type MIME, en-têtes de sécurité présents, poids total < 100 Ko.
- JavaScript : petites fonctions pures (découpage des évènements SSE, rendu d'une réponse à partir d'un JSON d'exemple dans un élément DOM) testées **sans outil supplémentaire obligatoire** : soit un fichier `tests/web/test_app.html` à ouvrir dans le navigateur qui affiche OK/KO, soit Node s'il est déjà installé (ne pas l'imposer).
- Exemples de réponses JSON (réponse, clarification, orientation, urgence, avec « Où aller ») dans `tests/fixtures/web/` pour développer l'affichage sans appeler Mistral.

## 9. Mesure du J17 (sur le téléphone Android de Pascal)

1. Poser **à la voix** « Ma carte d'identité expire le mois prochain, comment je la renouvelle ? » et **écouter** la réponse.
2. Activer « J'aide quelqu'un » et poser Q026 (père de 85 ans) : la réponse parle de « votre père ».
3. Tuile « Mes papiers » → une question proposée → réponse.
4. « Comment faire ma carte grise ? » → clarification en boutons → « Voiture » → réponse.
5. « Où refaire ma carte d'identité ? J'habite à Nantua. » → bloc « Où aller » avec le téléphone cliquable.
6. Q047 (urgence) → bandeau en tête, numéros cliquables.
7. Chrome DevTools, réseau « 4G lente » : premier affichage de l'accueil < 3 s.
8. Lighthouse Accessibilité ≥ 95 ; TalkBack lit la réponse dans l'ordre.
Coût attendu : < 0,05 $.

## 10. Critères de fin du J17

- Les 8 points du § 9 conformes (captures d'écran du téléphone dans `docs/captures/J17/`, sans donnée personnelle).
- `uv run pytest` vert ; README (lancement, essai sur Android), AGENTS.md (règles de l'interface) et journal mis à jour.
- Commit et push : « J17 : PWA – écrans accueil et réponse, voix ».
