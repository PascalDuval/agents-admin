# Spec J21 – Mise à jour quotidienne des fiches, alerte si le score baisse, taille Neon

Rédigée le 08/12/2026. À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`, `docs/spec-J20.md` (format),
la note locale `docs/mise-à-jour.md` et `docs/donnees.md`.
Point de départ : J20 – prompt C8, **96 %** de bout en bout (48/50), recherche ≈ 95 % en top 5 ; base Neon
429 Mo / 1 Go (+ table `retours`) ; fiches de l'archive du **30/11/2026**, jamais mises à jour depuis.
Ce qui existe déjà : `ingestion --download` (jamais essayé sur le vrai serveur), `index load-fiches`,
`index build` **incrémental** (morceaux créés / modifiés / supprimés par empreinte, garde-fou si plus de la moitié
des fiches disparaissent), `index stats` (tailles), `evals retrieval` (≈ 0,005 $), `evals e2e` (≈ 0,25 $).
**Portée J21** : une seule commande qui met la base à jour, vérifie que l'agent n'a pas régressé et prévient
Pascal sinon ; lancée chaque jour sur le PC jusqu'à la mise en ligne (J25), puis chez l'hébergeur.

## 1. Principes

- Aucune dépendance nouvelle. Secrets dans `.env` seulement ; `DATABASE_URL` jamais affichée (`db.masked_url()`).
- **Coût plafonné** : une mise à jour normale (quelques dizaines de fiches) coûte moins de 0,01 $ ; au-delà d'un
  plafond, la commande s'arrête **avant** de dépenser et prévient (§ 3).
- **Jamais de base cassée** : si une étape échoue, la base reste dans l'état de la veille (ou cohérente : fiches et
  morceaux de la même archive) et l'agent continue de répondre.
- Les évaluations de référence restent comparables : le jeu `evals/questions.jsonl` **n'est jamais modifié**
  automatiquement.

## 2. Commande `uv run python -m agent_admin.maj`

Nouveau module `src/agent_admin/maj/` (ou `agent_admin/maj.py`), qui enchaîne les fonctions existantes :

1. **Téléchargement** de la dernière archive (`download_archive`) dans `data/raw/fiches_particuliers_AAAAMMJJ.zip`.
   Si l'archive est identique à la dernière traitée (même empreinte SHA-256, notée dans `data/maj/etat.json`) :
   « Rien de nouveau », fin (code 0), sans appel payant.
2. **Ingestion** dans un dossier de travail (`data/maj/travail/`), pas directement dans `data/processed/` ;
   contrôles avant d'aller plus loin : 0 erreur de lecture ou moins de 1 % ; nombre de fiches entre 90 % et 110 %
   de la veille ; sinon arrêt + alerte.
3. **Différences** avec la base : fiches nouvelles, modifiées (`date_maj` ou contenu), disparues ; lecture de
   `redirections.xml` si présent dans l'archive (fiche remplacée par une autre) ; liste des fiches **datées dans
   le futur** (changements à venir, ex. 1er janvier), signalées dans le rapport.
4. **Estimation du coût** des embeddings (mode `--dry-run` de `index build`). Plafond par défaut **0,30 $**
   (réglable `MAJ_PLAFOND_DOLLARS`) ; au-delà : arrêt + alerte, à relancer à la main avec `--force` (cas attendu :
   grosse mise à jour de janvier).
5. **Mise à jour de la base** : `load-fiches` puis `build` incrémental (fiches disparues supprimées, garde-fou
   conservé). Puis copie du dossier de travail vers `data/processed/` (l'ancien gardé en `.prec`).
6. **Contrôle de la qualité** : `evals retrieval` sur les 50 questions, avec le cache de reformulation (mesure
   comparable, ≈ 0,005 $). **Alerte** si :
   - le top 5 baisse de plus de **2 points** par rapport à la référence (`data/maj/reference.json`, initialisée
     au J21 avec la mesure du jour) ;
   - une question du jeu attend une fiche qui **a disparu** ou a été redirigée (la question devient fausse : à
     corriger à la main par Pascal, jamais automatiquement) ;
   - une fiche attendue par le jeu a été modifiée (simple information, pas une alerte).
7. **Option `--e2e`** : lance aussi `evals e2e` (≈ 0,25 $) ; alerte si le score de bout en bout passe sous
   **92 %** ou si le hors périmètre n'est plus 5/5. Prévu **une fois par semaine** (dimanche), pas tous les jours.
8. **Taille Neon** (`store` : `pg_database_size`, tables `fiches`, `chunks`, `retours`) notée à chaque passage ;
   avertissement à **700 Mo**, alerte à **850 Mo** (le palier gratuit est de 1 Go).
9. **Ménage** : garder les **3 dernières archives** dans `data/raw/` (les autres supprimées), garder le rapport.

Sorties (rien n'est commité, `data/` est déjà ignoré par Git) :
- `data/maj/AAAA-MM-JJ.md` : rapport en français simple (archive, fiches +/~/−, fiches futures, coût réel, score,
  taille Neon, alertes) ;
- `data/maj/historique.csv` : une ligne par passage (date, fiches, modifiées, coût, top 5, e2e, taille, statut) ;
- `data/maj/etat.json` : dernière archive traitée, empreinte, date ;
- code de sortie : 0 = OK ou rien de nouveau, 1 = erreur technique, 2 = alerte qualité ou taille.

Options : `--dry-run` (télécharge, compare, estime, ne touche pas à la base, aucun appel payant), `--zip <chemin>`
(archive locale, pour les tests et pour rejouer), `--force`, `--e2e`, `--sans-eval`.

## 3. Prévenir Pascal (sans service payant)

- Le rapport commence par une ligne claire : « ✅ Mise à jour faite : 12 fiches modifiées, score 95,6 % (stable). »
  ou « ⚠️ À regarder : … » avec ce qu'il faut faire.
- **Avant le J25 (PC Windows)** : script `scripts/maj_quotidienne.ps1` qui lance la commande, écrit la sortie dans
  `data/maj/derniere_execution.log`, et **affiche une fenêtre Windows** (message simple, sans installation, ex.
  `System.Windows.Forms.MessageBox`) seulement si le code de sortie n'est pas 0. Encodage UTF-8 du script et de la
  sortie (accents corrects).
- Installation pas à pas dans le README, pour Pascal : **Planificateur de tâches Windows**, tâche « Mes démarches –
  mise à jour des fiches », tous les jours à **7 h 00**, « Exécuter dès que possible si une exécution planifiée a
  été manquée » (le PC peut être éteint à 7 h), dossier de départ = le dépôt ; une deuxième tâche le dimanche avec
  `--e2e`. Ce que Pascal doit voir à chaque étape. Claude Code **n'installe pas** la tâche lui-même : il donne la
  commande `schtasks` ou les clics, Pascal la crée.
- `GET /api/health?complet=1` : ajouter `fiches_du` (date de l'archive en base) et `maj` (`ok` / `alerte` /
  `inconnu`), sans détail technique. Servira à la surveillance au J25.
- Après la mise en ligne (J25) : même commande lancée par une tâche planifiée de l'hébergeur ; à décrire au J25.

## 4. Neon : `halfvec` ou pas

- Mesurer au J21 : taille actuelle après la première vraie mise à jour, et estimer le gain d'un passage à
  `halfvec(1024)` (moitié de la place des vecteurs et de l'index) **sans migrer** : calcul à partir de la taille de
  la colonne et de l'index (`pg_column_size`, `pg_relation_size` de l'index).
- Règle de décision, à écrire dans REPRISE.md : **pas de migration au J21** si la base reste sous 700 Mo ;
  migration (spec dédiée, avec mesure de la recherche avant et après) seulement si l'alerte de taille se déclenche.
- Vérifier que l'autovacuum de Neon récupère la place des morceaux supprimés (comparer la taille avant et après une
  mise à jour avec suppressions) ; noter le résultat.

## 5. Tests (sans réseau, sans Mistral, sans Neon sauf tests d'intégration déjà marqués)

- Archives de test fabriquées dans `tests/fixtures/maj/` (ou à la volée) : J0 (3 fiches), J1 (1 modifiée, 1
  nouvelle, 1 disparue, 1 redirigée, 1 datée dans le futur), archive identique, archive vide ou tronquée.
- Cas testés : « rien de nouveau » sans appel ; différences correctes ; plafond de coût → arrêt avant embedding et
  code 2 ; ingestion ratée → base inchangée ; garde-fou de suppression ; question du jeu dont la fiche disparaît →
  alerte ; baisse de 3 points du top 5 → alerte, baisse de 1 point → pas d'alerte ; seuils de taille ;
  rapport en français avec accents ; `historique.csv` complété ; ménage des archives (3 gardées) ;
  `/api/health?complet=1` avec `fiches_du` et `maj`.
- `uv run pytest` vert (484 réussis + nouveaux).

## 6. Mesure du J21

1. `uv run python -m agent_admin.maj --dry-run` : **vrai téléchargement** depuis data.gouv.fr (première fois),
   nombre de fiches, différences depuis le 30/11, fiches datées dans le futur, coût estimé.
2. Première vraie mise à jour (`uv run python -m agent_admin.maj`), coût réel annoncé avant (attendu < 0,05 $ pour
   environ 8 jours de changements) ; rapport `data/maj/AAAA-MM-JJ.md` lisible ; `index stats` cohérent.
3. Contrôle de la qualité : top 5 ≥ 93 % ; référence `data/maj/reference.json` créée.
4. `uv run python -m agent_admin.maj --e2e` une fois : **≥ 94 %** de bout en bout, hors périmètre 5/5 (≈ 0,25 $).
5. Relancer aussitôt : « Rien de nouveau », aucun appel payant, code 0.
6. Simulation d'alerte : `--zip` sur une archive de test où une fiche du jeu a disparu (base de test ou
   `--dry-run`) → fenêtre Windows affichée par `scripts/maj_quotidienne.ps1`.
7. Pascal crée la tâche planifiée en suivant le README ; « Exécuter » à la main dans le Planificateur : le journal
   `data/maj/derniere_execution.log` est écrit, accents corrects.
8. Taille Neon avant / après, estimation du gain `halfvec`, décision notée ; `/api/health?complet=1` montre
   `fiches_du`.
Coût attendu : ≈ 0,30 $ (e2e 0,25 $ + embeddings et recherche quelques centimes).

## 7. Critères de fin du J21

- Les 8 points du § 6 conformes.
- `uv run pytest` vert ; README (commande `maj`, tâche planifiée pas à pas, lecture du rapport), AGENTS.md
  (règles : plafond de coût, jeu de test jamais modifié automatiquement), `docs/mise-à-jour.md` (mis à jour ;
  le versionner s'il ne contient rien de local), `docs/reprise/journal_sessions.md`, `docs/reprise/planning.md`
  (J21 ✅) et `docs/REPRISE.md` (état, nouvelle date des fiches, décision `halfvec`, prochaine séance J22).
- Commit et push : « J21 : mise à jour quotidienne des fiches, alerte, taille Neon ».
