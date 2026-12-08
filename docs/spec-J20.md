# Spec J20 – Retours des usagers (« Utile ? », « Signaler une erreur »), rattrapage, revue de code, vieux Android

Rédigée le 08/12/2026. À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`, `docs/specifications.md`
(« Retour utilisateur », « Interface du palier 1 ») et `docs/spec-J19.md`.
Point de départ : J19 – PWA complète (écrans 1-3, partage, PDF, installation, hors-ligne, historique local),
8/8 essais sur Android, Lighthouse 100, `web/static/` ≈ 74 Ko hors icônes, pytest 441 réussis.
Les emplacements « Utile ? Oui / Non » et « Signaler une erreur » sont dans `index.html`, masqués et désactivés ;
aucune route serveur ne les reçoit encore.
**Portée J20** : recevoir les retours des testeurs (J26-J28) **sans aucune donnée personnelle**, corriger les
reliquats, revue de code avant la mise en ligne (J25), essai sur un téléphone lent. Pas de nouvel écran.

## 1. Principes (inchangés)

- Interface : HTML, CSS, JavaScript simples, sans framework ni dépendance nouvelle, `textContent` uniquement,
  RGAA, ≥ 18 px, ≥ 48 px, poids < 100 Ko hors icônes.
- **Aucune donnée personnelle conservée** : un retour ne contient **jamais** la question posée, la réponse
  rédigée, la commune, l'identifiant de session, l'adresse IP ni l'user-agent. Le journal du serveur non plus.
- Dépenses : seule l'étape 5.2 (évaluation de bout en bout) coûte, ≈ 0,30 $ ; l'annoncer avant de la lancer.

## 2. « Utile ? Oui / Non » (écran 2)

- Sous chaque réponse (`reponse` et `orientation`, pas les clarifications ni les erreurs) : « Cette réponse vous
  a-t-elle aidé ? » + deux boutons « 👍 Oui » / « 👎 Non » (texte visible, pas seulement l'emoji), ≥ 48 px.
- Après un clic : « Merci pour votre avis. » (`role="status"`) ; boutons désactivés pour cette réponse ; un seul
  vote par réponse (mémorisé dans l'entrée d'historique si elle existe).
- « Non » propose aussitôt « Dites-nous ce qui ne va pas » (ouvre le formulaire du § 3, facultatif).
- Hors ligne : boutons désactivés avec « Votre avis pourra être envoyé une fois connecté » (pas de file d'attente
  au palier 1).

## 3. « Signaler une erreur »

- Lien-bouton sous la source, sur l'écran 2 (et sur une réponse rouverte depuis l'historique).
- Formulaire **dans la page** (pas de `prompt()`), en 1 écran :
  1. « Quel est le problème ? » : choix en gros boutons radio : « Information fausse » · « Ce n'est pas ma
     démarche » · « Pas clair » · « Lien ou téléphone qui ne marche pas » · « Autre ».
  2. « Précisez si vous voulez (facultatif) » : zone de texte, **300 caractères** max, compteur visible ; aide en
     clair juste au-dessus : « N'écrivez ni nom, ni adresse, ni numéro de téléphone ou de dossier. »
  3. « Envoyer » / « Annuler ». Confirmation : « Merci, votre signalement a été envoyé. Il sera relu par une
     personne. »
- Rien n'est envoyé sans clic sur « Envoyer ».

## 4. Côté serveur : `POST /api/retour`

- Corps JSON validé (Pydantic, champs inconnus refusés) :
  `type` (`"utile"` | `"signalement"`), `utile` (bool, pour `utile`), `categorie` (une des 5 valeurs, pour
  `signalement`), `commentaire` (≤ 300 caractères, facultatif), `fiche` (identifiant `F\d+` ou `N\d+` de la
  source principale, facultatif), `kind` (`reponse` | `orientation`), `aidant` (bool), `historique` (bool : réponse
  rouverte depuis l'historique).
- Ajoutés par le serveur : date (jour seulement, pas l'heure), `PROMPT_VERSION`, commit court (`short_commit()`).
- **Commentaire nettoyé avant d'être enregistré** (`web/retours.py`, fonction pure testée) : adresses e-mail →
  `[e-mail]`, suites de 6 chiffres ou plus (avec espaces, points ou tirets) → `[numéro]`, URL hors
  `service-public.gouv.fr` → `[lien]`. Dire à l'écran que le texte est filtré n'est pas nécessaire.
- Stockage : table Neon `retours` (créée par `CREATE TABLE IF NOT EXISTS`, script dans `web/retours.sql` ou à côté
  de `index/schema.sql`) : `id`, `jour date`, `type`, `utile`, `categorie`, `commentaire`, `fiche`, `kind`,
  `aidant`, `historique`, `prompt_version`, `commit`. Aucune colonne pour question, réponse, IP ou session.
- Protections : limite de débit existante (`web/limits.py`, compteur séparé : 20 retours par jour et par IP, l'IP
  restant en mémoire seulement), taille du corps limitée (middleware existant), réponse `204`, erreurs en français.
  Si la base est injoignable : `503` + message simple ; jamais de trace contenant le commentaire dans le journal.
- Démo (`create_demo_app`) : `/api/retour` accepté et **non enregistré** (journal « retour reçu (démo) »), pour
  essayer gratuitement sur le téléphone.
- Lecture par Pascal : `uv run python -m agent_admin.web.retours` → tableau : nombre de « Oui » / « Non » par
  fiche, puis les signalements (jour, fiche, catégorie, commentaire). Option `--depuis JJ/MM/AAAA`. Accents
  corrects (`console.use_utf8_output()`).
- Service worker : `/api/retour` n'est pas intercepté (règle `/api/*` existante) ; si des fichiers statiques sont
  ajoutés, les inscrire dans `sw.js` et passer `CACHE` à `mes-demarches-v2`.

## 5. Rattrapage

1. **Affichage** : le bouton « Supprimer » de « Mes dernières réponses » prend un tiers de la ligne sur le Honor
   (remarque du J19) : bouton icône 🗑 de 48 × 48 px avec `aria-label="Supprimer : [titre]"`, titre sur toute la
   largeur restante.
2. **Texte de l'agent** (points ouverts de REPRISE.md § 8), dans le prompt → **C8** :
   - mode aidant : « son département », « sa caisse » (la personne aidée), jamais « votre » pour ce qui la
     concerne (essai 2 du J17) ;
   - passeport perdu : lire F21246 et corriger si la réponse courte et l'étape 1 se contredisent (mairie /
     commissariat, déclaration « en même temps que la demande ») ; ne changer le prompt que si c'est un défaut
     général, sinon le noter ;
   - Q047 : vérifier le 0 800 112 112 dans la fiche ; ne rien inventer.
   Puis **évaluation de bout en bout** (`uv run python -m agent_admin.evals e2e --no-cache --label "J20 C8"`,
   ≈ 0,25 $) : garder C8 seulement si le score reste **≥ 94 %** et hors périmètre 5/5 ; sinon revenir à C7 et
   noter pourquoi.
3. **Voxtral (secours vocal)** : pas de testeur encore, donc **non fait** ; décision reportée au J28 (retours des
   testeurs). Le noter dans REPRISE.md.

## 6. Revue de code (avant la mise en ligne du J25)

- Claude Code relit `src/agent_admin/web/` (Python et `static/`) et `src/agent_admin/agent/` avec la commande
  `/code-review` ou une relecture équivalente, en cherchant d'abord : fuite de données personnelles (journal,
  historique, retours, PDF, partage), injection HTML (`innerHTML`), CSP, en-têtes, limites, gestion des erreurs,
  cas où le service worker sert une vieille version.
- Livrable : `docs/revue-J20.md` : liste courte des constats (gravité, fichier:ligne, correction faite ou
  reportée). Corriger **seulement** les défauts sûrs et petits, avec un test ; le reste va dans le fichier pour le
  J25.
- Vérifier aussi : `uv run ruff check` (ou l'outil de style déjà dans le projet, sans en ajouter), absence de
  caractère 0x08 dans `src` et `tests` (piège du poste), aucun secret dans le dépôt (`git grep` sur `sk-`,
  `postgresql://`, `MISTRAL_API_KEY=`).

## 7. Essai « vieux Android, 4G »

Pascal n'a qu'un téléphone récent : simulation, plus un vrai appareil si un proche en prête un.
1. Chrome PC, DevTools : « 4G lente » + CPU « 4x slowdown », vider le cache : accueil utilisable **< 5 s**,
   réponse lisible pendant le flux, pas de blocage pendant le rendu de la checklist.
2. Lighthouse **Performance** (mobile, navigation privée sur `localhost`) : noter le score ; corriger seulement les
   gains simples (ex. `defer`, tailles d'icônes).
3. Si un vieux téléphone Android (Android 8 à 10) est disponible : accueil, une question en démo, checklist,
   partage SMS ; noter ce qui ne marche pas (voix, partage, installation), sans corriger au-delà du simple.

## 8. Tests

- Python : `/api/retour` (votes et signalements valides → 204 ; champ inconnu, catégorie inconnue, commentaire
  > 300 caractères, fiche mal formée → 422 en français ; limite 20/jour ; base injoignable → 503 ; rien dans le
  journal) ; nettoyage du commentaire (e-mails, numéros avec espaces/points/tirets, liens, texte normal intact) ;
  aucune colonne question / réponse / IP / session dans la table ; démo sans écriture ; CLI de lecture sur une
  base de test ou une fausse connexion (pas de Neon dans les tests unitaires si les autres tests n'en ont pas).
- JavaScript : affichage « Utile ? » seulement pour `reponse` / `orientation` ; un seul vote ; formulaire (choix
  obligatoire, compteur 300, envoi du bon JSON sans question ni réponse ni session) ; hors ligne → désactivé ;
  bouton « Supprimer » icône avec `aria-label`.
- `uv run pytest` vert (441 réussis + nouveaux), tests JavaScript OK.

## 9. Mesure du J20

1. Démo sur le Honor : « Oui » sur une réponse → « Merci pour votre avis », boutons désactivés.
2. Démo : « Non » → formulaire → « Pas clair » + commentaire → « Merci, votre signalement… ».
3. Vraie appli : un « Oui » et un signalement avec le commentaire « appelez-moi au 06 12 34 56 78 » →
   `uv run python -m agent_admin.web.retours` affiche le vote, le signalement avec `[numéro]`, et **aucune**
   question ni réponse.
4. Mode avion : « Utile ? » désactivé avec le message prévu.
5. « Mes dernières réponses » : bouton 🗑, titre sur toute la largeur (capture).
6. Évaluation C8 : score ≥ 94 %, hors périmètre 5/5 (ou retour à C7 justifié).
7. `docs/revue-J20.md` écrit ; défauts corrigés testés.
8. DevTools 4G lente + CPU ×4 : accueil < 5 s ; Lighthouse Accessibilité 100, Performance noté.
Coût attendu : ≈ 0,30 $ (évaluation C8 + 2 questions).

## 10. Critères de fin du J20

- Les 8 points du § 9 conformes, captures dans `docs/captures/J20/` sans donnée personnelle.
- `uv run pytest` vert, tests JavaScript OK ; README (retours, CLI de lecture), AGENTS.md (règle : un retour ne
  contient jamais question, réponse, IP ni session), `docs/reprise/journal_sessions.md`,
  `docs/reprise/planning.md` (J20 ✅) et `docs/REPRISE.md` (état, points ouverts mis à jour, prochaine séance J21)
  mis à jour.
- Après l'essai : règle de pare-feu retirée, option Chrome sur Disabled, données mobiles rallumées.
- Commit et push : « J20 : retours des usagers, rattrapage, revue de code ».
