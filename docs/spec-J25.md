# Spec J25 – Mise en ligne sur Koyeb (offre gratuite), pages légales complétées, IP réelle des usagers

Rédigée le 14/12/2026 pour la séance du mardi 15/12/2026. À donner à Claude Code avec AGENTS.md,
`docs/REPRISE.md`, `docs/spec-J24.md` (format), `docs/revue-J20.md` (« Reporté (J25) ») et `docs/legal-J24.md`
(§ 3 : emplacements à compléter).
Point de départ : J24 + rattrapage – 200 questions, **90,5 %** de bout en bout ; 4 pages légales ; le serveur
**refuse de démarrer avec `ENV=production`** tant qu'il reste un `[À COMPLÉTER` ; contact du service
`dao-zest@proton.me` ; **hébergeur choisi : Koyeb**, offre gratuite (compte ouvert par Pascal, gardé) ;
mise à jour quotidienne des fiches sur le PC de Pascal (tâche planifiée Windows, 7 h) qui écrit dans Neon.
**Portée J25** : une **URL publique HTTPS** de test qui sert la vraie appli, avec des limites par usager qui
marchent, des pages légales complètes et aucune donnée personnelle conservée en plus. Pas de nom de domaine payant.

## 1. Principes

- **Aucune dépense** : offre gratuite de Koyeb, sous-domaine `*.koyeb.app` fourni (HTTPS automatique), Neon
  gratuit (inchangé), Mistral pay-as-you-go avec le garde-fou budget du jour existant. Si une étape exige une
  carte bancaire ou une offre payante : **s'arrêter et le dire à Pascal**.
- Vérifier en ligne, le jour même, ce que dit **la documentation de Koyeb** (offre gratuite : mémoire, région,
  mise en veille, déploiement depuis GitHub ou Docker, variables secrètes, en-têtes transmis par son proxy,
  journaux et leur durée). Citer les pages (lien + date) dans `docs/deploiement-J25.md`. Ne rien supposer.
- Secrets (`MISTRAL_API_KEY`, `DATABASE_URL`) **uniquement** dans les variables secrètes de Koyeb, jamais dans le
  dépôt, l'image, les journaux ou la conversation. Claude Code donne à Pascal les clics à faire ; **Pascal colle
  lui-même** les secrets dans la console Koyeb.
- Nom de l'appli et du sous-domaine : neutre (ex. `mes-demarches-test`), **jamais `gouv`, `service-public`,
  `france`** ou ce qui ferait croire à un service officiel.
- Pas à pas pour Pascal (console Koyeb, téléphone) : une étape à la fois, avec ce qu'il doit voir.

## 2. Les 5 emplacements `[À COMPLÉTER]` (au début de la séance)

Claude Code les affiche un par un avec une proposition et **attend la réponse de Pascal** ; il ne remplit jamais
un nom ou une adresse de lui-même.
1. **Éditeur** (`mentions-legales.html`) : nom de Pascal, ou la formule prévue par la LCEN pour un éditeur non
   professionnel qui garde l'anonymat (identité confiée à l'hébergeur) : citer le texte et laisser Pascal choisir.
2. **Directeur de la publication** : idem (même choix).
3. **Hébergeur** : raison sociale, adresse et téléphone de **Koyeb**, recopiés de leurs mentions légales ou
   conditions (source citée).
4. **Durée des journaux** (`donnees-personnelles.html`) : nos journaux (sans question, réponse, commune ni IP,
   cf. J16) **et ceux de Koyeb** (son proxy voit l'IP de chaque visiteur) : durée selon la documentation de Koyeb ;
   si elle n'est pas écrite, le dire tel quel (« selon les conditions de l'hébergeur », avec lien).
5. **Base légale** : proposition « intérêt légitime (art. 6.1.f du RGPD) : fournir l'information demandée et
   protéger le service », marquée « à faire valider par un juriste avant le palier 2 » ; Pascal valide ou modifie.
Puis `ENV=production` en local : le serveur démarre (le contrôle ne bloque plus). Commit séparé
« J25 : pages légales complétées (choix de Pascal) ».

## 3. Préparer l'appli pour Koyeb

1. **Dockerfile** (ou buildpack Python si la doc Koyeb le recommande pour uv ; choisir et justifier) : image
   légère `python:3.12-slim`, dépendances installées par `uv sync --frozen --no-dev`, utilisateur non root,
   `ENV=production`, écoute sur `0.0.0.0:$PORT` (variable fournie par Koyeb, défaut 8000), **un seul worker**
   (sessions et limites en mémoire), `.dockerignore` (exclut `.env`, `data/`, `scratch/`, `.venv`, `.git`, `evals/`,
   `docs/captures/`, `tests/`). Taille de l'image notée.
2. **Mémoire** : vérifier en local (`docker stats` si Docker est installé, sinon mesure du processus) que l'appli
   tient largement dans la mémoire de l'instance gratuite (512 Mo d'après la doc à revérifier) pendant une réponse.
3. **Disque** : le conteneur peut repartir de zéro à tout moment (veille, redéploiement). Ce qui vit dans `data/`
   à l'exécution (cache de l'Annuaire, `data/maj/etat.json`) doit **marcher s'il est absent** : cache recréé, et
   `maj` lu depuis Neon (voir § 5). Aucun fichier indispensable dans `data/` en production.
4. **Démarrage à froid** (mise en veille après une période sans visite) : mesurer le temps de la première réponse
   après réveil ; si > 10 s, afficher dans la PWA un message d'attente simple (« Le service démarre, quelques
   secondes… ») au lieu d'une erreur. Pas de « ping » pour l'empêcher de dormir (contournement de l'offre).
5. **Contrôle de santé** Koyeb sur `GET /api/health` (sans `complet`, aucun accès à Neon).

## 4. IP réelle des usagers derrière le proxy de Koyeb (point le plus important de la revue du J20)

Sans correction, `request.client.host` est l'adresse du proxy : **tous les usagers partageraient la limite de
10 questions/min et 100/jour** (et 20 retours/jour), un seul usager bloquerait tout le monde.
1. Lire dans la doc de Koyeb **quel en-tête** porte l'IP du visiteur (`X-Forwarded-For`, `X-Real-IP` ou autre),
   et si le proxy **remplace** ou **complète** un en-tête envoyé par le client.
2. Fonction unique `client_ip(request)` (`web/limits.py`) : en production, prendre l'IP fournie par le proxy de
   confiance selon cette règle (si `X-Forwarded-For` est complété : l'entrée ajoutée par le proxy, c'est-à-dire la
   plus à droite, pas la première, qu'un client peut inventer) ; en local, `request.client.host`. Réglage
   `TRUST_PROXY_HEADERS` (faux par défaut, vrai sur Koyeb). Utilisée pour `/api/chat` et `/api/retour`.
   Alternative acceptée : `uvicorn --proxy-headers --forwarded-allow-ips=…` si la doc permet de restreindre les
   adresses de confiance ; ne **pas** mettre `*` sans avoir vérifié que Koyeb écrase l'en-tête.
3. L'IP reste **en mémoire seulement** (compteurs), jamais journalisée (test existant à garder).
4. **Vérification en ligne** (§ 7, points 4 et 5) sans endpoint de débogage public : un essai de limite depuis deux
   réseaux (Wi-Fi du PC et 4G du téléphone) et un essai avec un faux en-tête.

## 5. Mise à jour quotidienne : reste sur le PC

- L'offre gratuite de Koyeb ne fournit pas de tâche programmée : **la tâche Windows « Mes démarches – mise à jour
  des fiches » (7 h) reste**, elle met à jour Neon, que l'appli en ligne lit directement. Rien à changer pour les
  fiches.
- **Tâche du dimanche (`--e2e`, ≈ 1 $ sur 200 questions)** : la garder telle quelle ou la passer à une fois par
  mois : **question posée à Pascal** pendant la séance (budget Mistral plafonné à 11 €/mois ; les usagers en
  ligne consomment aussi).
- Corriger REPRISE.md : la ligne « Au J25 : supprimer les deux tâches planifiées » devient « les tâches restent
  sur le PC tant que l'hébergeur gratuit n'a pas de tâche programmée ; le PC doit être allumé ou ouvert le matin ».
- **État de la MAJ visible en ligne** : `maj` écrit son statut (date, `ok` / `alerte`, date de l'archive) dans une
  petite table Neon `maj_etat` (une ligne), lue par `/api/health?complet=1` à la place de `data/maj/etat.json`
  (repli sur le fichier en local). Ainsi Pascal voit depuis l'URL publique si la MAJ du matin a tourné. Tests.

## 6. Déploiement (pas à pas, Pascal dans la console Koyeb)

1. Pousser le code (branche `main`) ; vérifier que le dépôt GitHub ne contient ni `.env` ni `data/`.
2. Koyeb : créer le service depuis le dépôt GitHub (autoriser l'appli Koyeb sur **ce seul dépôt**) ou depuis
   l'image, région **Frankfurt** (UE), instance gratuite, port, contrôle de santé.
3. Variables : `ENV=production`, `TRUST_PROXY_HEADERS=1`, `MISTRAL_API_KEY` et `DATABASE_URL` en **secrets**
   (collés par Pascal), `BUDGET_JOUR_DOLLARS` (proposer 0,50 $ pour la période de test : à valider par Pascal).
4. Premier déploiement : journaux Koyeb lus avec Pascal (démarrage, aucune trace de secret ni de question).
5. Après le déploiement : URL notée dans README et REPRISE.md (ce n'est pas un secret, mais **ne pas la diffuser
   avant le J26**).

## 7. Mesure du J25 (sur l'URL publique, téléphone de Pascal en 4G et PC)

1. `https://<appli>.koyeb.app/api/health?complet=1` : `statut ok`, `base ok`, `fiches_du` = date du jour ou de la
   veille, `maj` = `ok`.
2. Téléphone **en 4G, sans l'option `chrome://flags`** (remise sur Disabled avant l'essai) : accueil, une question
   à la voix (le micro marche grâce au HTTPS), réponse sourcée, checklist, partage SMS, PDF.
3. **Installer l'appli** depuis Chrome Android (HTTPS) ; ouverture en mode avion ; dernières réponses lisibles.
4. **Limites par usager** : depuis le PC (Wi-Fi), envoyer 11 questions en moins d'une minute avec un petit script
   (`BUDGET` réglé bas ou questions très courtes ; coût annoncé, < 0,10 $) → la 11e reçoit le message de limite ;
   **dans la même minute**, le téléphone en 4G pose une question → **réponse normale** (preuve que les IP sont
   distinctes).
5. **Faux en-tête** : depuis le PC, mêmes requêtes avec `X-Forwarded-For: 1.2.3.4` (puis une autre valeur) →
   la limite s'applique quand même au PC (l'en-tête inventé est ignoré).
6. Réveil après veille : noter le temps de la première réponse ; message d'attente si > 10 s.
7. Pages légales en ligne : aucun `[À COMPLÉTER]`, Lighthouse Accessibilité 100 et Performance notée (mobile).
8. Journaux de l'appli sur Koyeb après les essais : ni question, ni réponse, ni IP, ni secret.
9. Après l'essai : retirer la règle du pare-feu Windows (`Remove-NetFirewallRule`, plus utile), option Chrome
   remise sur Disabled, données mobiles rallumées.
Coût attendu : < 0,20 $ (une dizaine de questions et l'essai de limite).

## 8. Critères de fin du J25

- Les 9 points du § 7 conformes ; `docs/deploiement-J25.md` : sources Koyeb (lien + date), choix (Dockerfile ou
  buildpack, en-tête d'IP retenu et pourquoi), réglages (sans valeur secrète), mesures, procédure de
  redéploiement et de retour en arrière (redéployer le commit précédent), ce qui coûterait si l'offre gratuite
  change.
- `uv run pytest` vert (`client_ip` : local, proxy, en-tête inventé ; `maj_etat` ; démarrage sans `data/`) ;
  README (URL, déploiement), AGENTS.md (règles : secrets dans Koyeb, un seul worker, IP par `client_ip`),
  `docs/revue-J20.md` (points reportés marqués faits), journal, `docs/reprise/planning.md` (J25 ✅) et
  `docs/REPRISE.md` (URL, tâches planifiées gardées, prochaine séance J26) mis à jour.
- Commit et push : « J25 : mise en ligne sur Koyeb ».
