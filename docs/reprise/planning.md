# Planning du palier 1 (état au 15/12/2026, J25 en partie fait, mise en ligne reportée)

Rythme : séances de 3 h, du lundi au vendredi, créneau par défaut 9 h 30 – 12 h 30. Le planning a été avancé plusieurs fois (le travail va plus vite que prévu) : J1 à J7 ont été faits du 30/11 au 02/12.
Agenda Google : événements titrés « [Agent admin] Jn – … » dans le calendrier lacsaplavud@gmail.com (identifiants en bas de page).

| Séance | Date | Statut | Contenu | Livrable |
|---|---|---|---|---|
| J1 | 30/11 | ✅ fait | Environnement : Git, VS Code, uv + Python 3.12 (venv hors OneDrive), Claude Code / Mistral Vibe, clé Mistral (pay-as-you-go), AGENTS.md + CLAUDE.md, squelette uv, client Mistral, smoke test | « Connexion OK », premier commit |
| J2 | 30/11 | ✅ fait | Exploration du flux DILA v3.5, `docs/donnees.md`, spec module A | Décision : parser les XML nous-mêmes |
| J3 | 30/11 | ✅ fait | Module A ingestion (2 910 fiches, 0 erreur) + démo naïve de questions | `data/processed/fiches.jsonl` |
| J4 | 02/12 | ✅ fait (contrôle manuel des 3 fiches non fait) | Base Neon (gratuit, Francfort) + pgvector, table fiches | 2 910 fiches en base |
| J5 | 02/12 | ✅ fait | Module B : découpage (25 406 morceaux), embeddings mistral-embed (~0,77 $), incrémental, base 429 Mo | `chunks` remplie |
| J6 | 02/12 | ✅ fait | Module B : recherche hybride + reformulation Mistral Small + regroupement par fiche | 3/4 questions de démo réussies |
| J7 | 02/12 | ✅ fait | Jeu de test : 29 questions annotées | `evals/questions.jsonl` |
| J8 | 03/12 | ✅ fait | 21 questions de plus (dont 5 hors périmètre : litige, urgence, juridique pointu, avec comportement « orienter ») | 50 questions |
| J9 | 04/12 | ✅ fait (avancé du 05/12) | Module F : évaluer la recherche (bonne fiche dans le top 5) | 84,4 % en top 5 |
| J10 | 05/12 | ✅ fait | Reformulation v2 + reclassement des 20 premières fiches par Mistral Small, cache de reformulations, rappel@20 ; étape 4 (poids du titre, sigles) mise en réserve ; docs/orientation.md | 95,6 % top 5 (J9 : 84,4 %), top 1 88,9 %, aidant 100 % en fiche acceptable |
| J11 | 05/12 | ✅ fait | Module C : réponse sourcée (JSON validé), fiche n° 1 développée, mode aidant, question large, filet urgences, CLI ; Mistral Medium retenu | Réponse sourcée, y compris Q026 |
| J12 | 06/12 | ✅ fait | Citations vérifiées (chiffres contrôlés contre la fiche, `agent/verify.py`) + contrôle de pertinence | 0 chiffre sans source |
| J13 | 07/12 | ✅ fait | Clarification (≤ 2 questions, « Je ne sais pas »), conversation multi-tours en mémoire, prompt C5 | Conversations scriptées conformes |
| J14 | 07/12 | ✅ fait | Module D : commune → INSEE → guichet compétent → coordonnées (API Annuaire), cache 7 j, bloc « Où aller » | 6/6 cas conformes |
| J15 | 07/12 | ✅ fait | Orientation (interlocuteurs fixes, France Services), bandeau d'urgence, stabilité, évaluation de bout en bout (prompt C7) | 94 % de bout en bout, hors périmètre 5/5 |
| J16 | 07/12 | ✅ fait | Module E : FastAPI (POST /api/chat en flux SSE, GET /api/health, DELETE session), sessions en mémoire, limites, budget du jour | 5 scénarios curl conformes |
| J17 | 07/12 | ✅ fait | PWA : écrans accueil et réponse, voix (Web Speech API), interrupteur aidant, démo sans Mistral, tests JS | 8/8 essais sur Android (Honor 200), Lighthouse 100 |
| J18 | 08/12 | ✅ fait | PWA : écran 3 « Agir » (checklist à cocher, Appeler · Itinéraire), « Envoyer à quelqu'un » (Web Share API), PDF (impression du navigateur) | 8/8 essais sur Android, Lighthouse 100 |
| J19 | 08/12 | ✅ fait | PWA : manifeste et icônes, service worker, hors-ligne, historique local (10 réponses, 30 jours, effaçable), mention IA | Appli installée, 8/8 essais (mode avion), Lighthouse 100 |
| J20 | 08/12 | ✅ fait | Boutons de retour (« Utile ? », « Signaler une erreur », table Neon `retours` sans donnée personnelle), rattrapage (bouton 🗑, prompt C8 : 96 %), revue de code (`docs/revue-J20.md`), test vieux Android 4G ; Voxtral reporté au J28 | Retours enregistrés, 6/6 essais, 4G lente + CPU 4x : 1,6 s, Lighthouse Performance 93 |
| J21 | 08/12 | ✅ fait | Mise à jour quotidienne des fiches (`python -m agent_admin.maj`, tâche planifiée Windows), alerte si le score baisse (fenêtre Windows), taille Neon (pas de halfvec sous 700 Mo) | MAJ automatique : fiches du 08/12, 95,6 % top 5, 96 % e2e, 8/8 points |
| J22 | 11/12 → 14/12 | ✅ fait | Jeu de test vers 200 questions (1/2) : 75 candidates préparées par Claude Code (11/12), relues par Pascal (72 OK, 3 supprimées), champ `lot`, Q001-Q050 figées, référence de la MAJ liée au nombre de questions | 122 questions ; top 5 : 95,6 % (Q001-Q050), 90,6 à 93,8 % (Q051-Q122) |
| J23 | lun. 14/12 | ✅ fait | Bout en bout sur 122 questions, urgence médicale, reformulation R3 (aidants), annotations Q095 / Q104, 78 candidates Q123-Q200 préparées, relues par Pascal (78 OK) et ajoutées au rattrapage du 14/12 | **90,2 %** de bout en bout sur 122 (départ 88,5 %) ; **rattrapage : 200 questions, 90,5 %** de bout en bout, hors périmètre 21/21, recherche 93,3 % |
| J24 | lun. 14/12 (15 h 30) | ✅ fait | Mentions légales (licence DILA), conditions, données personnelles, déclaration d'accessibilité, purge des `retours` à 12 mois, brouillon du courriel à la DILA (usage commercial) | 4 pages légales (emplacements `[À COMPLÉTER]` pour le J25), `docs/legal-J24.md`, 0 $ |
| J25 | mar. 15/12 | 🟡 en partie (mise en ligne **reportée**) | Pages légales complétées (choix de Pascal) ; `client_ip` (IP derrière le proxy), table `maj_etat`, démarrage sans `data/`, Dockerfile, message « Le service démarre » ; `--e2e` mensuel. **Arrêt** : Koyeb n'a plus d'offre gratuite pour un nouveau compte ; plafond Mistral du mois atteint | Image prête (293 Mo, 87 Mo de mémoire, démarrage 24,5 s sur 0,1 vCPU) ; `docs/deploiement-J25.md` ; pas d'URL publique |
| J26 | mer. 16/12 | à faire | Recruter 10-20 testeurs (France Services, association d'aide au numérique, aidants) | Testeurs confirmés |
| J27 | lun. 04/01 | à faire | Sessions de test (1) | Notes |
| J28 | mar. 05/01 | à faire | Sessions de test (2) + tri des retours | Corrections priorisées |
| J29 | mer. 06/01 | à faire | Corrections prioritaires, redéploiement | Version corrigée |
| J30 | jeu. 07/01 | à faire | Bilan et décision palier 2 | Bilan d'une page |

Agenda réorganisé le 14/12 : J22, J23 et J24 le 14/12 (J24 à 15 h 30), puis J25 le 15/12 et J26 le 16/12. Pas de séance prévue du 17/12 au 22/12 (**marge**). Relecture des candidates Q123-Q200 et rattrapage (ajout, mesure sur 200 questions) faits le 14/12. Pause du 23/12 au 03/01 (fêtes) ; J27 à J30 du 04/01 au 07/01. Le recrutement des testeurs (J26) peut commencer dès maintenant, en parallèle.

## Identifiants des événements Google Agenda (compte lacsaplavud@gmail.com)

J1 u2pqpc5ss9gabvp4tsetj0qvi0 · J2 it42gkom66p2gb53r0k1se3k6c · J3 ffcquf1g86avpjrg4gohv7diao · J4 iton3ov3tp1mo5tfomnaq0d818 · J5 661m04l9cgdtaf58c7ts5dvh7o · J6 2nrku84tgnoffqons480pkm35k · J7 26n3j3da4bubfv4u8qk7d63290 · J8 ev7bp3279v3hropratq6adsirs · J9 fmfojnqiiuqv3jspfoon0oh7fk · J10 g2r66qcq5a8472rie904pom73s · J11 i13ni6vkevqqj5unbv8h25e4lg · J12 g9jv3akhfp6qmo33fong479lvs · J13 uf7dcqm8kp1oi8b3mv8308hc2o · J14 tlbog179i2jfakef710fj8aggg · J15 t28c4mir9414fna3p2imebm1n4 · J16 hvru1cbug1f6emmk9k6bp5828o · J17 9m8ah1fb1mik3u3ic7et82apj8 · J18 1ki36tuieajkb57k8es6k55448 · J19 g5qtb38nc59lijb3echb264oig · J20 nq5n6jbjicnoft434c8perfcj8 · J21 kqtdjnf7bi0t6tjeoi5f7vuecc · J22 bdciq7f9dmrff97598ttpinr8k · J23 2c3baleooo4avk26199lpcql8k · J24 ptu6su5o800t5onkg7blg9l0ro · J25 a283g62d41s4r2fdavbn98djio · J26 a9a3t0nia0bfc3i760ibqlrndc · J27 4m8jrmpjm0hqb3qi6dcermb5so · J28 dbi9l2v82h4j3k4d7msmn6cdtk · J29 n723j4lfnb9ugsgnpurs4rv18o · J30 9k6gha3gqf4t9po0soh7pap4p4
