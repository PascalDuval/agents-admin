# REPRISE DU PROJET – à lire en premier

Point d'entrée pour reprendre le projet « Agent administratif » (palier 1) dans une nouvelle conversation Claude,
sous un **nouveau compte Anthropic** ou avec un autre assistant. Ce fichier se suffit à lui-même : rien d'utile ne
reste dans l'ancien compte. État au **15/12/2026, J25 en partie fait**. Prochaine étape : **trouver un hébergeur gratuit**
(UE, sans carte bancaire) puis finir la mise en ligne (J25 bis) ; voir § 2.3 et `docs/deploiement-J25.md`.

## 1. Le projet en 5 lignes

Agent conversationnel qui répond aux questions des particuliers sur les démarches administratives françaises en
citant les fiches officielles Service-Public.gouv.fr (DILA). Public prioritaire : personnes peu à l'aise avec le
numérique et leurs aidants. Palier 1 = MVP « l'agent qui répond » : PWA mobile Android, aucune donnée personnelle
conservée, IA 100 % Mistral. Porteur : Pascal, solo, 3 h par jour, Windows, VS Code + Claude Code. Budget : aucune
dépense hors crédits Mistral (pay-as-you-go, plafond 11 €/mois).

## 2. Démarrer la prochaine séance (J25) sans heurt

### 2.1 Changement de compte Claude
1. Dans VS Code, extension Claude Code : se déconnecter, puis se connecter avec le nouveau compte. Le code, `.env`,
   `CLAUDE.md` → `AGENTS.md` ne dépendent pas du compte : rien d'autre à refaire.
2. La mémoire locale de Claude Code (`C:\Users\karap\.claude\projects\…\memory\`) reste sur le PC, mais **elle n'est
   pas indispensable** : son contenu est recopié au § 7 ci-dessous.
3. Dans claude.ai (pilotage, rédaction des specs) : créer un projet, y déposer ce fichier, `docs/specifications.md`,
   `docs/reprise/*.md`, `AGENTS.md` et les dernières specs (`docs/spec-J19.md` à `docs/spec-J21.md` comme modèles).
   Reconnecter Google Agenda si l'on veut tenir le planning à jour.

### 2.2 Vérifier que tout marche (2 minutes, gratuit)
```
git pull
uv sync
uv run pytest                                  # attendu : 626 réussis, 2 ignorés
uv run python -m agent_admin.web.demo          # PWA avec réponses d'exemple, sans Mistral : http://127.0.0.1:8000
```

### 2.3 J25 (15/12) : mise en ligne reportée

J25 fait (`docs/deploiement-J25.md`) : pages légales **complétées** (éditeur et directeur de la publication : Pascal
Duval ; hébergeur Koyeb, téléphone non publié → dpo@koyeb.com ; durée des journaux non publiée par Koyeb ; base
légale : intérêt légitime, à faire valider) : le serveur démarre avec `ENV=production`. Code prêt pour un hébergeur :
`client_ip` (dernière entrée de `X-Forwarded-For` si `TRUST_PROXY_HEADERS=1`), table Neon `maj_etat`, nom et date
du fichier source lus dans Neon, `Dockerfile` (un seul worker), message « Le service démarre » dans la PWA ;
`--e2e` le **1er dimanche du mois** seulement (décision de Pascal). Mesures en local (0,1 vCPU, 512 Mo) :
démarrage 24,5 s, 87 Mo au pic, image 293 Mo.
**Arrêts** : (1) **Koyeb n'offre plus d'instance gratuite aux nouveaux comptes** (billet du 17/02/2026 : moyen de
paiement et offre payante obligatoires, Pro 29 $/mois) ; décision de Pascal : **reporter la mise en ligne** tant
qu'un hébergeur gratuit n'est pas trouvé. Les pages légales nomment Koyeb : à changer avec l'hébergeur. (2)
**Plafond de dépenses Mistral du mois atteint** (erreur 402 le 15/12, après une question à 9 h 30) : Pascal le
relève (Admin Panel > Billing > Limits, et Billing > Subscription) ; tant qu'il est atteint, la MAJ de 7 h échoue
(`maj_etat` = erreur). Tâches planifiées : **restent sur le PC** (pas de tâche programmée chez un hébergeur
gratuit) ; le PC doit être allumé ou ouvert le matin.
Reste du J25 (spec § 6-7) : déploiement, IP réelle vérifiée en ligne (deux réseaux, faux en-tête), installation en
HTTPS, réveil après veille, Lighthouse en ligne, journaux de l'hébergeur. Tests JavaScript du message de réveil
écrits, **pas encore lancés** (`tests/web/test_app.html`).

Rappel J24 (14/12) :

J24 fait (`docs/legal-J24.md`) : 4 pages légales dans l'appli (`mentions-legales.html`, `conditions.html`,
`donnees-personnelles.html`, `accessibilite.html`), liées depuis le pied de chaque écran, « service indépendant, non
officiel », déclaration d'accessibilité « non conforme » (pas d'audit) ; `retours` purgés après 12 mois par `maj` ;
brouillon du courriel à la DILA (`docs/courriel-DILA-J24.md`, **à envoyer par Pascal**). Coût 0 $.
**À compléter au J25** : 5 emplacements `[À COMPLÉTER : …]` (éditeur, directeur de publication, hébergeur,
durée des journaux, base légale) ; contact du service : **dao-zest@proton.me** (rempli le 14/12) ; hébergeur choisi :
**Koyeb** (instance gratuite 512 Mo, Frankfurt, veille après 1 h sans visite ; compte créé par Pascal le 14/12 ; la
MAJ quotidienne reste sur le PC, pas de tâche programmée en gratuit) ; conservation chez Mistral : 30 jours (politique de
confidentialité, rempli le 14/12 ; courriel à privacy@mistral.ai envoyé, réponse attendue ; **demande de ZDR envoyée via le formulaire d'assistance le 15/12/2026, en attente** : si accordée, mettre à jour `donnees-personnelles.html`, `docs/legal-J24.md` et `tests/web/test_legal.py`) ; refus de l'entraînement Mistral
**désactivé le 14/12/2026** (il ne l'était pas avant ; capture dans `docs/captures/J24/`) ;
le serveur refuse de démarrer avec `ENV=production` tant qu'il en reste. Liste : `docs/legal-J24.md` § 3.
Vérifié par Pascal (14/12) : Lighthouse Accessibilité 100 sur les 4 pages, clavier, zoom 200 %, lecteur d'écran,
hors connexion : tout OK.
**Poids de la PWA** (décision de Pascal, 14/12) : seuls les fichiers de l'ouverture comptent dans les 100 Ko
(≈ 80 Ko) ; chaque page légale ≤ 6 Ko.

Rappel J23 :
J23 fait (`evals/relecture_J23.md`) : **90,2 % de bout en bout sur 122 questions** (départ 88,5 %), J7-J8 96 %,
hors périmètre 13/13, 0 chiffre sans source ; reformulation **R3** (recherche 95,4 à 97,2 % en top 5) ; bandeau
« urgence médicale » (15 / 112) et « envie d'en finir » (3114). Référence de la MAJ : **94,5 %** (R3, 14/12).
Seuil d'alerte du bout en bout de la MAJ (`maj/quality.py`, `E2E_MIN`) abaissé de 92 à **88 %** (décision de
Pascal, 14/12 ; 92 % avait été fixé sur 50 questions).
**Rattrapage fait (14/12)** : 78 candidates relues par Pascal (78 OK) et ajoutées : `evals/questions.jsonl` =
**200 questions** (Q123-Q200, lot `J23`). Bout en bout **90,5 %** (J7-J8 98 %, J22 87,5 %, J23 88,5 %), hors
périmètre 21/21, 0 chiffre sans source ; recherche 93,3 % ; référence de la MAJ **92,2 %** sur 200 questions. Points
ouverts (bilan dans `evals/relecture_J23.md`, « Rattrapage ») : 3 « aucune fiche » à tort (Q149, Q165, Q182),
bandeaux d'urgence manquants (« a avalé », « ne répond plus », 119, fugue), annotations à proposer (Q131, Q136,
Q139, Q158). Le `--e2e` du dimanche coûte ≈ 1 $.
`evals/questions.jsonl` = 200 questions ; **ne jamais le modifier sans demande explicite**. Pistes de recherche
notées (poids du titre dans le plein texte, Q089 / Q097 ; pages « Dossier ») : spec dédiée si besoin.
Points reportés à la mise en ligne (J25) : voir `docs/revue-J20.md`.

### 2.4 Premier message conseillé
- **À Claude (claude.ai)** :
  > Je reprends un projet en cours. Lis docs/REPRISE.md, puis docs/reprise/planning.md et
  > docs/reprise/journal_sessions.md. Tu me guides pas à pas (je travaille seul, 3 h par jour, sous Windows, avec
  > Claude Code dans VS Code) et tu écris les specs de séance que je donne à Claude Code, sur le modèle de
  > docs/spec-J21.md. Contraintes : IA uniquement Mistral, aucune dépense, jamais de secret dans les fichiers ou la
  > conversation. On en est au J25 : lis aussi docs/legal-J24.md et docs/revue-J20.md, puis écris docs/spec-J25.md.
- **À Claude Code (VS Code)**, une fois la spec déposée :
  > Lis AGENTS.md, docs/REPRISE.md et docs/spec-J25.md, puis fais le J25. Commite d'abord la spec avec planning.md et REPRISE.md.

## 3. Où est quoi

| Fichier | Contenu |
|---|---|
| `AGENTS.md` | Règles du projet, stack, structure, conventions, commandes (lu par Claude Code via `CLAUDE.md`). |
| `README.md` | Installation, commandes de chaque module, mesures, essai sur Android. |
| `docs/specifications.md` | Specs complètes des 3 paliers. |
| `docs/reprise/planning.md` | Les 30 séances J1-J30 : statut, contenu, livrables, identifiants Google Agenda. |
| `docs/reprise/journal_sessions.md` | Historique détaillé séance par séance : décisions, erreurs, mesures, coûts, points ouverts. |
| `docs/reprise/conventions.md` | Annotation du jeu de test et comportements attendus de l'agent. |
| `docs/reprise/maquette_pwa.md` | Les 3 écrans de la PWA. |
| `docs/spec-*.md` | Specs des modules et des séances (J19, J20, J21 = format le plus récent). |
| `docs/mise-à-jour.md` | Mise à jour des fiches : rythme observé, coûts, taille Neon, décision `halfvec`. |
| `docs/revue-J20.md` | Revue de code avant la mise en ligne : corrigé, vérifié, reporté au J25. |
| `docs/orientation.md` | Règles d'orientation (interlocuteurs humains, urgences). |
| `docs/legal-J24.md` | Pages légales : sources consultées, points à faire valider par un juriste, emplacements (tous remplis au J25). |
| `docs/deploiement-J25.md` | Mise en ligne : sources Koyeb, arrêt (plus d'offre gratuite), choix (Dockerfile, IP), mesures locales, redéploiement. |
| `docs/courriel-DILA-J24.md` | Brouillon du courriel à la DILA (licence, usage commercial), à envoyer par Pascal. |
| `docs/donnees.md` | Flux DILA v3.5 et champs des API Annuaire. |
| `docs/captures/J17/` à `docs/captures/J21/` | Captures des essais sur Android. |
| `evals/questions.jsonl` | Jeu de référence : 200 questions (Q001-Q050 figées, Q051-Q122 lot `J22`, Q123-Q200 lot `J23`). **Ne jamais le modifier sans demande explicite.** |
| `evals/questions_candidates_J23.md` | 78 candidates Q123-Q200, relues par Pascal (78 OK) et ajoutées au jeu. |
| `evals/questions_candidates_J22.md` | Candidates du J22 avec la relecture de Pascal (colonne « Pascal »). |
| `evals/rapports/` | Rapports de mesure ; `evals/relecture_J11.md` : bilan et points ouverts de l'agent ; `evals/relecture_J22.md` : échecs de la recherche sur Q051-Q122 ; `evals/relecture_J23.md` : bout en bout sur 122 puis 200 questions, corrections, échecs restants. |
| `tests/fixtures/web/` | 7 vraies réponses JSON de l'API (pour la démo et les tests de l'interface). |

## 4. Avancement (fin de J24)

| Module | État |
|---|---|
| A – ingestion | ✅ 2 911 fiches (archive du 08/12/2026), 0 erreur ; **mise à jour quotidienne** (`python -m agent_admin.maj`, tâche planifiée Windows à 7 h, `--e2e` le dimanche) |
| B – index | ✅ Neon + pgvector (452 Mo / 1 Go), 25 430 morceaux, recherche hybride + reformulation + reclassement Mistral Small ; reformulation R3 (J23) : 93,3 % en top 5 sur 200 questions |
| C – agent | ✅ réponse sourcée (Mistral Medium), chiffres vérifiés contre la fiche, mode aidant, clarification, conversation, orientation, urgences (J23 : urgence médicale 15 / 112) ; prompt C8 (J20 : « son département » en mode aidant, réponse courte cohérente avec les étapes) |
| D – Annuaire | ✅ guichet compétent (adresse, horaires, téléphone), cache 7 j |
| F – évaluation | ✅ 96 % de bout en bout sur 50 questions avec C8 (94 % avec C7), hors périmètre 5/5, aidant 12/12 ; inchangé sur les fiches du 08/12 (J21). J22 : **122 questions** (lot J22 : Q051-Q122), recherche 95,6 % (Q001-Q050) et 90,6 à 93,8 % (Q051-Q122) en top 5 ; **200 questions** (rattrapage du J23) : **90,5 % de bout en bout** (J7-J8 98 %, hors périmètre 21/21), recherche 93,3 % |
| E – API web | ✅ FastAPI : `/api/chat` (flux SSE), `/api/health` (`fiches_du`, `maj` depuis le J21), `DELETE /api/session/{id}`, `/api/retour` (J20, table Neon `retours` sans donnée personnelle) ; sessions en mémoire ; 10/min, 100/jour ; budget du jour |
| E – PWA | 🟡 J17 fait : écrans accueil et réponse, voix, aidant ; 8/8 essais sur Android, Lighthouse 100. J18 fait : écran 3 checklist, partage (SMS, WhatsApp), PDF ; 8/8 essais sur Android, Lighthouse 100. J19 fait : appli installée sur le Honor, hors-ligne (mode avion), historique local effaçable ; 8/8 essais, Lighthouse 100. J20 fait : « Utile ? Oui / Non », « Signaler une erreur », bouton 🗑, revue de code ; 6/6 essais, 4G lente + CPU 4x : 1,6 s, Lighthouse Performance 93 et Accessibilité 100. J24 fait : pages légales (mentions, conditions, données personnelles, accessibilité), cache `v2`. **Reste : J25 mise en ligne HTTPS** (remplir les `[À COMPLÉTER]`) |

## 5. Commandes utiles

```
uv run python -m agent_admin.web.demo                       # démo gratuite (exemples JSON)
uv run python -m agent_admin.maj                            # mise à jour des fiches (≈ 0,02 $ ; --dry-run gratuit)
uv run uvicorn agent_admin.web.app:app                      # vraie appli (payant à chaque question)
uv run python -m agent_admin.agent "question"               # agent en ligne de commande
uv run python -m agent_admin.web.retours                    # avis et signalements des usagers (--depuis JJ/MM/AAAA)
uv run python -m http.server 8001                           # puis http://localhost:8001/tests/web/test_app.html (tests JS)
                                                            #      http://localhost:8001/tests/web/apercu.html (aperçu des réponses)
uv run python -m agent_admin.evals e2e --no-cache --label "…"   # évaluation de référence (≈ 1 $ sur 200 questions)
uv run python -m agent_admin.maj --nouvelle-reference           # après tout changement du jeu de test (≈ 0,03 $)
```
Node n'est pas installé et n'est pas imposé : les tests JavaScript tournent dans le navigateur (OK/KO à l'écran).
Claude Code peut aussi les lancer dans Chrome sans fenêtre (`chrome.exe --headless=new --virtual-time-budget=10000
--dump-dom http://127.0.0.1:8001/tests/web/test_app.html`, puis chercher `Tous les tests sont OK`).

### Essai sur le téléphone Android (Honor 200) – méthode qui marche
Le câble USB **ne marche pas** avec ce Honor (la demande « Autoriser le débogage USB » n'apparaît jamais). On passe
par le Wi-Fi de la maison (détails dans le README, « Essai sur un téléphone Android », méthode 3) :
1. Wi-Fi du PC en profil « Privé » (fait) ; IP du PC au 08/12 : `192.168.0.41` (à revérifier, elle peut changer).
   **Sur le téléphone, couper les données mobiles** pendant l'essai (sinon `ERR_ADDRESS_UNREACHABLE` : la
   demande part par la 4G, J18).
2. Pare-feu, PowerShell **administrateur** :
   `New-NetFirewallRule -DisplayName "Mes demarches - essai J17 (port 8000)" -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -RemoteAddress LocalSubnet -Action Allow`
3. Serveur : `uv run uvicorn agent_admin.web.app:app --host 0.0.0.0 --port 8000` (payant à chaque question) ;
   démo gratuite : `uv run uvicorn agent_admin.web.demo:create_demo_app --factory --host 0.0.0.0 --port 8000`.
4. Téléphone, Chrome : `chrome://flags` → « Insecure origins treated as secure » → `http://192.168.0.41:8000` →
   Enabled → Relaunch (sinon micro et lecture refusés) ; puis ouvrir `http://192.168.0.41:8000`.
5. Après l'essai : Ctrl+C, `Remove-NetFirewallRule -DisplayName "Mes demarches - essai J17 (port 8000)"`, option
   Chrome remise sur Disabled.
6. Lighthouse : sur le PC, fenêtre de navigation privée, `http://localhost:8000` (une extension de Chrome fausse le
   score en fenêtre normale) ; mode « Instantané » pour mesurer un écran ouvert.

## 6. Comptes et services (aucun secret ici)

| Service | Usage | Remarque |
|---|---|---|
| GitHub | Dépôt synchronisé avec `C:\Users\karap\OneDrive\Bureau\Projets\IA-admin\depot` | Indépendant d'Anthropic |
| Mistral | `MISTRAL_API_KEY` | Pay-as-you-go, plafond 11 €/mois ; entraînement sur les appels API **désactivé le 14/12/2026** (menu Confidentialité) ; modèles Labs désactivés : ne jamais les activer |
| Neon | `DATABASE_URL` (pooler, Francfort) | Gratuit, 1 Go ; 452 Mo |
| Google Agenda (lacsaplavud@gmail.com) | Événements « [Agent admin] Jn » | Identifiants en bas de `docs/reprise/planning.md` |
| Anthropic / Claude | Pilotage (claude.ai) + Claude Code | Changement de compte : se reconnecter dans l'extension, rien d'autre |

Secrets uniquement dans `.env` (jamais commité ; modèle `.env.example` : `MISTRAL_API_KEY`, `DATABASE_URL`).
Environnement Python hors OneDrive : variable utilisateur Windows `UV_PROJECT_ENVIRONMENT=C:\Users\karap\.venvs\agent-admin`.

## 7. Façon de travailler (à transmettre au nouveau Claude)

- **Séances numérotées Jn**, chacune avec sa spec `docs/spec-Jn.md`. Claude Code lit la spec en entier, commite
  d'abord la spec, propose un plan court si on le lui demande, puis implémente étape par étape avec les tests.
- **Dépenses** : tout appel payant à Mistral est annoncé avec son coût ; « fais le Jn » vaut feu vert pour les
  mesures de la spec ; toujours donner le coût réel à la fin.
- **Accents** : doivent s'afficher correctement partout (chaque CLI appelle `console.use_utf8_output()`).
- **Secrets** : ne jamais afficher `DATABASE_URL` en entier (`db.masked_url()`).
- **Fin de séance** : `uv run pytest` vert ; mise à jour du README, d'AGENTS.md et du journal
  (`docs/reprise/journal_sessions.md`) ; commit « Jn : … » ; push. Ne jamais commiter `.env`, `data/`, `scratch/`.
- **Piège du poste** : les scripts passés en heredoc par l'outil Bash de Claude Code transforment `\b`, `\n` en
  caractères de contrôle. Toute modification contenant des barres obliques inverses (regex) passe par l'outil
  Edit ou par un script écrit avec Write ; vérifier ensuite l'absence du caractère 0x08 dans `src` et `tests`.
- **Pascal** veut des explications pas à pas, en français simple, une étape à la fois quand il manipule
  (téléphone, pare-feu…), avec ce qu'il doit voir à chaque étape.

## 8. Choses en suspens

**À faire par Pascal**
- [ ] Retirer la règle du pare-feu (§ 5, étape 5), remettre l'option `chrome://flags` sur Disabled et rallumer les
      données mobiles du téléphone. Désinstaller l'appli « Mes démarches » du téléphone n'est pas nécessaire.
- [ ] Désactiver le débogage USB / les options pour les développeurs du Honor (facultatif).
- [ ] Vérifier que le mot de passe Neon a bien été réinitialisé (il avait été exposé dans une conversation).
- [ ] Contacter des testeurs (France Services, associations, aidants) avant les fêtes.
- [ ] Envoyer le courriel à la DILA (`docs/courriel-DILA-J24.md`, compléter la signature) et noter la réponse.
- [x] Vérifier les 4 pages légales (Lighthouse, lecteur d'écran sur le tableau, clavier, zoom 200 %, mode avion) :
      `docs/legal-J24.md` § 5.
- [x] Préparer pour le J25 : adresse e-mail dédiée au service (dao-zest@proton.me), hébergeur (Koyeb). (Fait le 14/12 : refus de
      l'entraînement Mistral ; durée de conservation = 30 jours ; courriel à privacy@mistral.ai envoyé, noter la
      réponse et la « zero data retention » si accordée.)
- [ ] Laisser le PC allumé ou s'y connecter le matin : la mise à jour tourne à 7 h (ou dès l'ouverture de la
      session). Une fenêtre « Mes démarches : mise à jour à regarder » = lire `data\maj\` (rapport du jour).
- [ ] Les tâches planifiées restent sur le PC tant que l'hébergeur gratuit n'a pas de tâche programmée ; le PC doit
      être allumé ou ouvert le matin (`--e2e` : 1er dimanche du mois seulement, J25).
- [ ] Relever le plafond de dépenses Mistral (Admin Panel > Billing > Limits) puis vérifier que la MAJ repasse
      (`uv run python -m agent_admin.maj`).
- [ ] Trouver un hébergeur gratuit (UE, sans carte bancaire), puis spec J25 bis.

**Points ouverts de l'agent (texte des réponses, pas l'interface)**
- Corrigés au J20 (C8) : « son département » en mode aidant ; passeport perdu (F21246 a deux cas : tout de suite
  en mairie, ou plus tard à la police ; la réponse donne maintenant la condition) ; Q047 : le 0 800 112 112 est
  bien dans F1524 et F33954 (numéro de rappel des secours), rien d'inventé.
- Q002 (retraite, F17904 attendue, F1761 donnée) : seul échec de l'évaluation C8, déjà connu (J10).
- Stabilité de la recherche non atteinte (2 questions instables) ; bilan dans `evals/relecture_J11.md`.

**Décisions reportées**
- Taille Neon : **décision J21 : pas de migration `halfvec`** tant que la base reste sous 700 Mo (452 Mo au
  08/12 ; gain estimé ≈ 150 Mo). La mise à jour avertit à 700 Mo et alerte à 850 Mo ; migration alors avec une
  spec dédiée (mesure de la recherche avant et après).
- Captures d'écran dans le manifeste (fenêtre d'installation plus riche, facultatif) et installation en HTTPS :
  **J25** (mise en ligne).
- Secours vocal Voxtral : reporté au **J28** (pas encore de testeur au J20), seulement si les testeurs en ont besoin.
- Revue J20, reportés au **J25** : IP réelle derrière le proxy de l'hébergeur (limites), durée de conservation
  des retours (ex. 12 mois, à écrire dans les conditions) ; détails dans `docs/revue-J20.md`.
- J24 : demander à donnees-dila@dila.gouv.fr si l'usage commercial des fiches est possible.
- Reliquats anciens : contrôle manuel de F1341, F12006, F265 ; exports `.docx`/`.pdf` des specs à archiver ou supprimer.
