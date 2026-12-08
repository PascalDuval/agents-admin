# Spec J18 – PWA : checklist (écran 3), « Envoyer à quelqu'un », PDF

Rédigée le 08/12/2026. À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`, `docs/reprise/maquette_pwa.md`
(écran 3 « Agir »), `docs/specifications.md` (« Interface du palier 1 ») et `docs/spec-J17.md`.
Point de départ : J17 – écrans 1 (Choisir) et 2 (Comprendre), voix, 8/8 essais sur Android, Lighthouse 100,
page ≈ 40 Ko. Les boutons « Ma checklist » et « Envoyer à quelqu'un » existent déjà dans `index.html`, masqués et
désactivés.
**Portée J18** : écran 3 (Agir) : checklist à cocher, bloc « Où aller » avec « Appeler » et « Itinéraire »,
partage par le menu Android, PDF. Manifeste, service worker, hors-ligne et historique local au J19 ; « Utile ? » et
« Signaler une erreur » au J20.

## 1. Principes (inchangés depuis le J17)

- HTML, CSS, JavaScript simples dans `src/agent_admin/web/static/`, **sans framework, sans dépendance nouvelle**
  (ni Python ni JavaScript), sans étape de compilation. Poids total de la page **< 100 Ko**.
- Texte ≥ 18 px, zones tactiles ≥ 48 px, contrastes RGAA ≥ 4,5:1, aucune information portée par la seule couleur,
  2 niveaux de navigation au plus, mention « Vous parlez à une IA » sur chaque écran.
- Tout texte venant de l'API est inséré avec `textContent` (jamais `innerHTML`).
- **Aucune donnée personnelle ne quitte le téléphone** : la checklist, le partage et le PDF sont fabriqués dans le
  navigateur. **Aucune nouvelle route serveur, aucun appel Mistral** au J18 (tout se développe avec la démo et les
  exemples JSON de `tests/fixtures/web/`).
- La CSP actuelle (`default-src 'self'`…) reste inchangée : pas de script, de police ni de carte externes.

## 2. Écran 3 – Agir (checklist)

Accès : bouton **« Ma checklist »** sous une réponse de type `reponse` (rendu visible et actif seulement si la
réponse a au moins une étape ou une pièce). Masqué pour une clarification, une orientation sans étape ou une erreur.

Contenu, dans cet ordre :
1. Titre « Ma checklist » + rappel de la question en une ligne + titre de la fiche source.
2. **Cases à cocher** (vrais `<input type="checkbox">` avec `<label>`, zone tactile ≥ 48 px) :
   - « Les étapes » : chaque `steps[].text`, numérotée ;
   - « Les pièces à préparer » : chaque `documents[].text` (section absente si la liste est vide).
   Une case cochée : texte barré **et** coche visible (pas seulement la couleur) ; compteur lisible
   « 2 sur 5 faits » (`aria-live="polite"`).
3. **Bon à savoir** (court) : coût (`cost.text`) et délai (`delay.text`) s'ils existent.
4. **Où aller** (si `ou_aller` contient un guichet) : nom, adresse, horaires, et deux gros boutons :
   - **« Appeler »** : lien `tel:` du premier téléphone (réutiliser `phoneHref`) ;
   - **« Itinéraire »** : lien `geo:LAT,LON?q=LAT,LON(NOM)` (ouvre l'appli de cartes Android), à partir de
     `guichets[].position` = [longitude, latitude] (**attention à l'ordre**) ; en repli, si pas de position,
     lien OpenStreetMap de recherche sur l'adresse (nouvel onglet). Nom et adresse encodés avec
     `encodeURIComponent`.
   Si pas de guichet mais `where.text` existe : afficher « Où s'adresser : … » sans boutons.
5. Boutons d'action : **« Envoyer à quelqu'un »**, **« Télécharger en PDF »**, **« Retour à la réponse »**.
6. Source et mentions (comme l'écran 2) : « Source : [titre] — mise à jour le JJ/MM/AAAA », mention IA et DILA.

Navigation : « Retour à la réponse » revient à l'écran 2 sans perdre la réponse ; le bouton retour d'Android
fait de même (`history.pushState` / `popstate`, un seul niveau). « Nouvelle question » efface aussi la checklist.
L'état des cases reste **en mémoire JavaScript** pendant la session (pas de `localStorage` : ça viendra au J19).
Focus déplacé sur le titre de l'écran 3 à l'ouverture.

## 3. « Envoyer à quelqu'un » (Web Share API)

- Fonction pure `checklistText(answer, checked)` qui fabrique un **texte brut** court, lisible dans un SMS :
  ```
  Ma démarche : Renouveler ma carte d'identité
  À faire :
  ☐ 1. Trouvez une mairie équipée…
  ☑ 2. Prenez rendez-vous…
  Pièces : …
  Où aller : Mairie - Nantua, 17 rue de l'Hôtel-de-Ville, 01130 Nantua – 04 74 75 20 55
  Source : https://www.service-public.gouv.fr/particuliers/vosdroits/F21089 (mise à jour le 13/11/2026)
  Réponse d'une IA, à vérifier sur la fiche officielle.
  ```
  **Ne pas inclure la question posée**, seulement le titre de la fiche : la question peut contenir des éléments
  personnels (âge, maladie, commune…).
  Longueur visée < 1 000 caractères ; si plus long, couper les « Pièces » et finir par « Détails sur la fiche ».
- Bouton « Envoyer à quelqu'un » : `navigator.share({ title, text })` si disponible (Chrome Android : menu SMS,
  WhatsApp, mail). Annulation par l'usager (`AbortError`) : aucun message d'erreur.
- **Repli** si `navigator.share` n'existe pas (PC, vieux navigateur) : trois boutons « Copier le texte »
  (`navigator.clipboard.writeText`, message « Texte copié »), « Par SMS » (`sms:?body=` + texte encodé),
  « Par e-mail » (`mailto:?subject=…&body=…`).
- Le partage ne demande aucun serveur : rien n'est envoyé à notre API.
- Le bouton « Envoyer à quelqu'un » de l'écran 2 fait la même chose (même texte).

## 4. « Télécharger en PDF »

Solution retenue, **sans bibliothèque** : une feuille de style d'impression (`@media print` dans `app.css`) +
`window.print()`. Sur Android, Chrome propose « Enregistrer au format PDF » ; sur PC, « Microsoft Print to PDF »
ou « Enregistrer au format PDF ».
- À l'impression : seulement l'écran 3 (en-tête « Mes démarches – ma checklist », date du jour, cases, où aller,
  source, mentions) ; boutons, pied et autres écrans masqués ; noir sur blanc, 12 pt, cases dessinées `☐` / `☑`
  selon l'état coché ; liens imprimés en clair (URL de la fiche écrite en toutes lettres).
- `document.title` mis temporairement à « Checklist – [titre de la fiche] » pour que le fichier PDF ait un nom
  parlant, puis rétabli (`afterprint`).
- Sous le bouton, une phrase d'aide : « Choisissez “Enregistrer au format PDF” dans la fenêtre qui s'ouvre. »
- Si l'essai sur le Honor montre que `window.print()` ne marche pas, **le dire et s'arrêter** : on décidera
  ensemble d'une autre solution (ex. génération côté serveur) au lieu d'ajouter une dépendance sans accord.

## 5. Accessibilité (vérifications du J18)

Cases à cocher utilisables au clavier et avec TalkBack (« case cochée / non cochée » annoncé) ; un seul `h1` par
écran, titres de sections en `h2` ; boutons « Appeler » et « Itinéraire » avec libellé complet
(`aria-label="Appeler Mairie - Nantua"`) ; zoom 200 % sans perte ; focus visible. Lighthouse Accessibilité ≥ 95
sur l'écran 3 (ouvert avec la démo).

## 6. Tests

- JavaScript (`tests/web/test_app.html`, OK/KO dans le navigateur ou Chrome sans fenêtre, cf. REPRISE.md § 5) :
  `checklistText` (avec et sans pièces, cases cochées ou non, sans la question posée, longueur coupée), lien
  « Itinéraire » (ordre longitude/latitude, encodage du nom, repli sans position), rendu de l'écran 3 à partir de
  `reponse.json`, `reponse_apres_choix.json` (avec pièces), `ou_aller.json` (avec guichet) ; pas de bouton
  « Ma checklist » pour `clarification.json` et `orientation.json`.
- Python (`tests/web/test_pwa.py`) : les boutons ne sont plus marqués `hidden disabled` dans `index.html` mais
  l'écran 3 existe ; `app.css` contient un bloc `@media print` ; poids total < 100 Ko ; CSP inchangée.
- `uv run pytest` vert (427 réussis + nouveaux tests).

## 7. Mesure du J18 (sur le téléphone Android de Pascal)

Démo gratuite d'abord (`uv run python -m agent_admin.web.demo`), puis vraie appli pour les points 5 et 6.
Méthode Wi-Fi de REPRISE.md § 5 (vérifier l'IP du PC, règle de pare-feu, option Chrome).
1. Réponse carte d'identité → « Ma checklist » → étapes cochables, compteur « 1 sur N faits ».
2. Réponse carte grise (avec pièces) → section « Les pièces à préparer » présente.
3. Réponse Nantua → « Appeler » ouvre le composeur ; « Itinéraire » ouvre l'appli de cartes sur la mairie.
4. « Envoyer à quelqu'un » → menu de partage Android → **SMS** : le texte arrive lisible, accents corrects, sans
   la question posée (envoyer à soi-même).
5. Même chose par **WhatsApp ou mail** (au choix).
6. « Télécharger en PDF » → fichier PDF enregistré dans Téléchargements, lisible, cases cochées visibles, nom du
   fichier parlant.
7. Bouton retour d'Android depuis l'écran 3 → revient à la réponse, sans quitter l'appli.
8. Lighthouse Accessibilité ≥ 95 sur l'écran 3 ; TalkBack annonce l'état des cases.
Coût attendu : < 0,05 $ (points 5 et 6 seulement en vraie appli, quelques requêtes).

## 8. Critères de fin du J18

- Les 8 points du § 7 conformes (captures dans `docs/captures/J18/`, sans donnée personnelle ni numéro de
  téléphone de Pascal).
- `uv run pytest` vert, tests JavaScript OK ; README (écran 3, partage, PDF), AGENTS.md (règles de l'interface),
  `docs/reprise/journal_sessions.md`, `docs/reprise/planning.md` (J18 ✅) et `docs/REPRISE.md` (état, prochaine
  séance J19) mis à jour.
- Après l'essai : retirer la règle de pare-feu et remettre l'option Chrome sur Disabled (sauf si J19 le lendemain).
- Commit et push : « J18 : PWA – checklist, partage, PDF ».
