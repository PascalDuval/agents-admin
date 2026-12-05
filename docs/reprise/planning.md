# Planning du palier 1 (état au 04/12/2026, 19 h)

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
| J8 | 03/12 | fait | 21 questions de plus (dont 5 hors périmètre : litige, urgence, juridique pointu, avec comportement « orienter ») | 50 questions |
| J9 | 04/12 | ✅ fait (avancé du 05/12) | Module F : évaluer la recherche (bonne fiche dans le top 5) | 84,4 % en top 5 |
| J10 | 05/12 | ✅ fait | Reformulation v2 + reclassement des 20 premières fiches par Mistral Small, cache de reformulations, rappel@20 ; étape 4 (poids du titre, sigles) mise en réserve ; docs/orientation.md | 95,6 % top 5 (J9 : 84,4 %), top 1 88,9 %, aidant 100 % en fiche acceptable |
| J11 | 05/12 (avancé) | en cours (spec : docs/spec-module-C.md) | Module C : réponse sourcée (Mistral Large, JSON validé), fiche n° 1 développée, mode aidant, question large (2-3 pistes max), filet urgences, CLI | Réponse sourcée, y compris Q026 |
| J12 | dim. 06/12 | à faire | Citations vérifiées + contrôle de pertinence (pas de source hors sujet) | 0 source inventée ou hors sujet |
| J13 | lun. 07/12 | à faire | Clarification (≤ 2 questions) ; France par défaut (onglet étranger seulement si mentionné) ; fiches à zones : cas général par défaut ; mode aidant (« votre père », proposer congé de proche aidant si l'aidant travaille) ; ton sobre pour les décès | Conversation multi-tours |
| J14 | mar. 08/12 | à faire | Module D : commune → INSEE (geo.api.gouv.fr) → guichet compétent (API Compétence géographique) → coordonnées (API Annuaire) ; type de guichet depuis PivotLocal ; cache | Guichet compétent avec adresse et horaires |
| J15 | ven. 11/12 | à faire | Hors périmètre + orientation via outil Annuaire ; évaluation bout en bout sur 50 questions. **Lancer les premiers contacts testeurs (période des fêtes)** | Premier score bout en bout |
| J16 | sam. 12/12 | à faire | Module E : FastAPI (POST /chat streaming, GET /health) | API testée |
| J17 | dim. 13/12 | à faire | PWA : écrans accueil et réponse, voix (Web Speech API), interrupteur aidant | Question à la voix sur Android |
| J18 | lun. 14/12 | à faire | PWA : checklist, Web Share API, PDF | Checklist partagée par SMS |
| J19 | mar. 15/12 | à faire | PWA : manifeste, service worker, hors-ligne, historique local, mention IA | Appli installée, ouverte en mode avion |
| J20 | mer. 16/12 | à faire | Boutons de retour, rattrapage, revue de code, test vieux Android 4G | Retours enregistrés |
| J21 | jeu. 17/12 | à faire | Mise à jour quotidienne des fiches, alerte si score baisse, surveiller taille Neon (halfvec si besoin) | MAJ automatique |
| J22 | ven. 18/12 | à faire | Jeu de test vers 200 questions (1/2) | 125 questions |
| J23 | sam. 19/12 | à faire | Jeu de test 200 questions (2/2) + score | ≥ 90 % bonne fiche citée |
| J24 | dim. 20/12 | à faire | Mentions légales (licence DILA), CGU, RGAA, question usage commercial DILA | Pages légales |
| J25 | lun. 21/12 | à faire | Mise en ligne chez un hébergeur UE (Scaleway, OVH, Clever Cloud…) | URL publique de test |
| J26 | mar. 22/12 | à faire | Recruter 10-20 testeurs (France Services, association d'aide au numérique, aidants) | Testeurs confirmés |
| J27 | lun. 04/01 | à faire | Sessions de test (1) | Notes |
| J28 | mar. 05/01 | à faire | Sessions de test (2) + tri des retours | Corrections priorisées |
| J29 | mer. 06/01 | à faire | Corrections prioritaires, redéploiement | Version corrigée |
| J30 | jeu. 07/01 | à faire | Bilan et décision palier 2 | Bilan d'une page |

Pas de séance les mer. 09/12 et jeu. 10/12. Week-ends travaillés à partir du 06/12. Pause / marge du 23/12 au 03/01 (fêtes : peu de testeurs disponibles) ; les tests utilisateurs reprennent le 04/01.

## Identifiants des événements Google Agenda (compte lacsaplavud@gmail.com)

J1 u2pqpc5ss9gabvp4tsetj0qvi0 · J2 it42gkom66p2gb53r0k1se3k6c · J3 ffcquf1g86avpjrg4gohv7diao · J4 iton3ov3tp1mo5tfomnaq0d818 · J5 661m04l9cgdtaf58c7ts5dvh7o · J6 2nrku84tgnoffqons480pkm35k · J7 26n3j3da4bubfv4u8qk7d63290 · J8 ev7bp3279v3hropratq6adsirs · J9 fmfojnqiiuqv3jspfoon0oh7fk · J10 g2r66qcq5a8472rie904pom73s · J11 i13ni6vkevqqj5unbv8h25e4lg · J12 g9jv3akhfp6qmo33fong479lvs · J13 uf7dcqm8kp1oi8b3mv8308hc2o · J14 tlbog179i2jfakef710fj8aggg · J15 t28c4mir9414fna3p2imebm1n4 · J16 hvru1cbug1f6emmk9k6bp5828o · J17 9m8ah1fb1mik3u3ic7et82apj8 · J18 1ki36tuieajkb57k8es6k55448 · J19 g5qtb38nc59lijb3echb264oig · J20 nq5n6jbjicnoft434c8perfcj8 · J21 kqtdjnf7bi0t6tjeoi5f7vuecc · J22 bdciq7f9dmrff97598ttpinr8k · J23 2c3baleooo4avk26199lpcql8k · J24 ptu6su5o800t5onkg7blg9l0ro · J25 a283g62d41s4r2fdavbn98djio · J26 a9a3t0nia0bfc3i760ibqlrndc · J27 4m8jrmpjm0hqb3qi6dcermb5so · J28 dbi9l2v82h4j3k4d7msmn6cdtk · J29 n723j4lfnb9ugsgnpurs4rv18o · J30 9k6gha3gqf4t9po0soh7pap4p4
