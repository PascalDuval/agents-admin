# Spec J24 – Mentions légales, conditions d'utilisation, données personnelles, accessibilité

Rédigée le 14/12/2026 pour la séance du jour (15 h 30). À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`,
`docs/spec-J23.md` (format), `docs/revue-J20.md` (points reportés) et `docs/specifications.md` (risques et
« Licence »).
Point de départ : J23 – 90,2 % de bout en bout sur 122 questions ; PWA complète ; `static/conditions.html` est une
**page provisoire** (« En bref » : IA, pas de conseil juridique, mémoire 30 min, historique local, retours) ;
mise en ligne au J25.
**Portée J24** : les pages légales **dans l'appli**, rédigées en français simple, prêtes pour la mise en ligne ;
une déclaration d'accessibilité ; le brouillon du courriel à la DILA. **Pas de dépense Mistral**, pas de changement
de l'agent.

## 1. Principes

- Claude Code **n'est pas juriste** : les textes sont des brouillons sérieux, appuyés sur des sources officielles
  citées dans `docs/legal-J24.md` (lien + date de consultation). Chaque point incertain est listé « à faire valider
  par un juriste avant le palier 2 ». **Rien n'est inventé** (ni numéro, ni obligation, ni durée).
- Vérifier les sources **en ligne le jour même** (elles changent) : au minimum
  - licence des fiches : page du jeu de données sur data.gouv.fr (« Fiches pratiques et ressources de
    Service-Public.gouv.fr Particuliers ») et `service-public.gouv.fr/P10004` (« Mise à disposition des
    données ») ; idem pour l'Annuaire de l'administration ;
  - LCEN (loi 2004-575, art. 6) pour les mentions obligatoires, cas d'un **particulier non professionnel** ;
  - CNIL (RGPD : information des personnes, durées de conservation, droits) ;
  - règlement européen sur l'IA (obligation d'informer qu'on parle à une IA) ;
  - conditions de Mistral AI sur la conservation des données envoyées à l'API (pages « privacy » et « zero data
    retention » de docs.mistral.ai, aide Mistral) : écrire ce qu'elles disent vraiment, pour notre offre.
- **Ne pas laisser croire à un service officiel** : « Mes démarches » est un service **indépendant**, non affilié
  à l'administration ni à la DILA ; pas de Marianne, de logo ni de nom qui prête à confusion. Le dire sur chaque
  page légale et une fois sur l'accueil (ligne discrète sous le pied).
- Ton : phrases courtes, ≥ 18 px, titres clairs, liens explicites ; RGAA comme les autres écrans.
- Données personnelles de Pascal : **aucune adresse personnelle publiée** sans son accord. Utiliser des
  emplacements à remplir `[À COMPLÉTER : …]` (ex. hébergeur, contact), visibles dans le code et listés dans le
  rapport, à remplir au J25. Un test vérifie qu'il n'en reste aucun en production (variable `ENV=production`).

## 2. Pages (dans `src/agent_admin/web/static/`, liées depuis le pied de chaque écran)

1. **`mentions-legales.html`** : éditeur (personne physique non professionnelle, selon ce que permet la LCEN ;
   contact par une adresse dédiée `[À COMPLÉTER]`), directeur de publication, hébergeur `[À COMPLÉTER au J25]`,
   **sources des données** : « Service-Public.gouv.fr / DILA », licence exacte (nom et lien), URL du fichier,
   date de la dernière mise à jour des fiches (lue dans `/api/health?complet=1` → `fiches_du`, affichée par
   `app.js`), même chose pour l'Annuaire ; modèles d'IA utilisés (Mistral AI, nom des modèles depuis `config.py`) ;
   mention « service indépendant, non officiel ».
2. **`conditions.html`** (remplace la page provisoire) : objet du service (information, pas conseil juridique ni
   démarche à la place de l'usager), réponses d'une IA à vérifier sur la fiche, responsabilité limitée, urgences
   (bandeaux et numéros, « en cas de danger, appelez le 112 »), usage normal (limites de débit), gratuité pendant
   le test, droit applicable, date de version.
3. **`donnees-personnelles.html`** (nouvelle) : tableau simple « quoi / pourquoi / combien de temps / où » :
   - question et conversation : mémoire du serveur, 30 min au plus ; **transmises à Mistral AI** (sous-traitant,
     UE) pour produire la réponse : durée de conservation chez Mistral **telle qu'écrite dans leurs conditions** ;
     opt-out de l'entraînement (fait au J1, à revérifier dans la console) ;
   - adresse IP : en mémoire pour les limites (10/min, 100/jour), jamais écrite dans un fichier ;
   - avis et signalements : table `retours`, sans question ni réponse ; **durée de conservation : 12 mois**
     (décision reportée du J20 : à appliquer dans le code, purge par `agent_admin.maj` ; test) ;
   - historique : seulement sur le téléphone, 30 jours, effaçable ;
   - journaux du serveur : sans question, réponse, commune ni IP (vérifié au J16) ;
   - base légale (à faire valider : intérêt légitime / consentement), droits (accès, effacement, opposition :
     rien n'est relié à une personne, l'expliquer simplement), contact, réclamation à la CNIL (lien).
   Lien depuis le formulaire « Signaler une erreur » et depuis le micro (« la voix est transcrite par votre
   navigateur » : vérifier qu'avec Chrome Android la reconnaissance passe par Google, et le dire).
4. **`accessibilite.html`** : déclaration d'accessibilité **volontaire** : état « partiellement conforme » ou
   « non conforme » faute d'audit complet (choisir le terme exact selon le RGAA, sans prétendre à une conformité
   non auditée), ce qui a été vérifié (Lighthouse 100, TalkBack, clavier, zoom 200 %, contrastes), limites connues
   (voix dépendante du navigateur, PDF via l'impression), contact pour signaler un problème, recours (Défenseur des
   droits) si applicable.

Service worker : ajouter les nouvelles pages au pré-cache et passer `CACHE` à la version suivante. Manifeste et
CSP inchangés. Poids total < 100 Ko hors icônes.

## 3. Vérification RGAA rapide (en plus de Lighthouse)

Sur l'accueil, la réponse, la checklist et les 4 pages légales : contrastes (outil de Chrome), navigation au
clavier seule (ordre, focus visible, pas de piège), TalkBack (titres, liens, tableau de `donnees-personnelles`
lu correctement : vrais `<th scope>`), zoom 200 %, texte lisible sans CSS. Résultats dans `docs/legal-J24.md`
(« ce qui a été vérifié »), défauts simples corrigés, les autres listés.

## 4. Courriel à la DILA (usage commercial)

`docs/courriel-DILA-J24.md` : brouillon court et poli à donnees-dila@dila.gouv.fr : présentation du projet
(assistant indépendant, gratuit en test, réponses citant les fiches et la date), questions précises : la licence
du flux permet-elle un usage commercial futur (palier 2) ? conditions de mention ? usage par une IA (extraits
reformulés, liens) ? fréquence recommandée de téléchargement. **Claude Code ne l'envoie pas** : Pascal l'envoie
lui-même (ou demande à Claude de le préparer dans Gmail).

## 5. Tests

- Les 4 pages sont servies (200, `lang="fr"`, un seul `h1`, lien retour accueil, mention « Vous parlez à une
  IA », mention « service indépendant ») ; liens du pied présents sur tous les écrans.
- Aucune page ne contient `Marianne`, `gouv.fr` comme nom du service, ni de logo officiel (contrôle simple).
- `[À COMPLÉTER` interdit quand `ENV=production` (test du contrôle, pas de la valeur).
- Purge des `retours` de plus de 12 mois (fonction pure + appel dans `maj`, sans Neon dans le test unitaire).
- `fiches_du` affiché dans les mentions légales (test JS, données d'exemple).
- Pré-cache du service worker à jour ; poids < 100 Ko.
- `uv run pytest` vert (569 réussis + nouveaux), tests JavaScript OK.

## 6. Mesure du J24 (PC, démo gratuite ; téléphone facultatif)

1. Les 4 pages s'ouvrent depuis le pied de l'accueil, de la réponse et de la checklist ; retour accueil.
2. Mentions légales : licence exacte avec lien, date des fiches = celle de `/api/health?complet=1`.
3. Données personnelles : chaque ligne du tableau correspond au code (relecture croisée : sessions 30 min, IP en
   mémoire, `retours` 12 mois, historique 30 jours, Mistral selon ses conditions).
4. Lighthouse Accessibilité 100 sur les 4 pages ; TalkBack ou lecteur d'écran du PC lit le tableau.
5. Mode avion (appli installée) : les pages légales s'ouvrent.
6. `docs/legal-J24.md` : sources consultées (lien + date), points à faire valider par un juriste, liste des
   `[À COMPLÉTER]` pour le J25.
Coût attendu : 0 $.

## 7. Critères de fin du J24

- Les 6 points du § 6 conformes ; brouillon du courriel DILA prêt.
- `uv run pytest` vert ; README (pages légales), AGENTS.md (règles : service indépendant, pas de logo officiel,
  `[À COMPLÉTER]` interdits en production, `retours` 12 mois), journal, `docs/reprise/planning.md` (J24 ✅) et
  `docs/REPRISE.md` (état, à compléter au J25, prochaine séance J25) mis à jour.
- Commit et push : « J24 : mentions légales, conditions, données personnelles, accessibilité ».
