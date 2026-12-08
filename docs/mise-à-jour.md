# Mise à jour des fiches Service-Public

Note de conception (versionnée depuis le J21). Mode d'emploi détaillé : README, « Mise à jour quotidienne des
fiches (J21) ».

## Commande

| Commande | Effet |
|---|---|
| `uv run python -m agent_admin.maj` | Télécharge la dernière archive, met la base à jour (seuls les morceaux changés sont revectorisés), contrôle la recherche, écrit le rapport `data/maj/AAAA-MM-JJ.md`. |
| `uv run python -m agent_admin.maj --dry-run` | Télécharge, compare, estime le coût ; ne touche pas à la base ; gratuit. |
| `uv run python -m agent_admin.maj --e2e` | En plus : évaluation de bout en bout (≈ 0,25 $), une fois par semaine. |
| `uv run python -m agent_admin.maj --taille` | Taille de la base et gain estimé de `halfvec`. |
| `uv run python -m agent_admin.ingestion --download` | Ancienne commande (module A seul) : télécharge et traite l'archive, sans toucher à la base. |

- URL de téléchargement : `https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac`
  (archive d'environ 24 Mo). Téléchargement vérifié sur le vrai serveur le 08/12/2026 (certificats de Windows via
  `truststore`, nécessaire derrière l'antivirus du poste).
- Lancement automatique : tâche planifiée Windows chaque jour à 7 h et le dimanche à 7 h 30 avec `--e2e`
  (`scripts/maj_quotidienne.ps1`), jusqu'à la mise en ligne (J25) ; ensuite, tâche planifiée de l'hébergeur.

## Rythme de publication observé

- La DILA a publié **deux archives différentes le 08/12/2026** (14 h 44, puis avant 14 h 58 : une fiche de plus
  modifiée) : le flux peut changer plusieurs fois par jour. Un passage quotidien suffit.
- Pas de publication attendue le week-end : l'archive du dimanche est en général celle du samedi (« Rien de
  nouveau ») ; l'évaluation du dimanche tourne quand même.
- Archive du 30/11 → archive du 08/12 : **2 911 fiches** (1 nouvelle, F39940), **248 modifiées**, 0 disparue.
  Sur les 248 : 113 ont une nouvelle date de mise à jour ; les autres ont seulement changé de liens (téléservices,
  formulaires, références). Effet en base : 31 morceaux créés, 715 modifiés, 7 supprimés (sur 25 430).
- Rythme mesuré auparavant sur l'archive du 30/11 : 167 fiches modifiées sur 30 jours (≈ 6 %), de 117 à 249 par
  mois. Des fiches peuvent être **datées dans le futur** (changements qui entrent en vigueur à une date donnée,
  par exemple les montants du 1er janvier) : elles sont listées dans le rapport.

## Coûts mesurés (08/12/2026)

| Passage | Coût |
|---|---|
| Première mise à jour (8 jours de changements, 746 morceaux revectorisés) | 0,0305 $ d'embeddings + 0,012 $ de contrôle de la recherche |
| Mise à jour d'une fiche | 0,012 $ (contrôle de la recherche, avec le reclassement Mistral Small) |
| Rien de nouveau | 0 $ |
| Évaluation de bout en bout (`--e2e`) | 0,25 $ |

Ordre de grandeur : ≈ 0,02 $ par jour + 0,25 $ par semaine, soit ≈ 1,6 $ par mois. Plafond par passage
(`MAJ_PLAFOND_DOLLARS`) : 0,30 $ ; au-delà, arrêt avant de dépenser et relance à la main avec `--force` (grosse
mise à jour de janvier).

## Taille de la base Neon

- 440,6 Mo avant la première mise à jour, 451,8 Mo après (+ 11 Mo : anciennes versions des 715 morceaux réécrits).
  L'autovacuum de Neon est passé juste après (36 lignes mortes restantes) : la place est réutilisée par les mises à
  jour suivantes, mais pas rendue au disque.
- `halfvec(1024)` : gain estimé ≈ 150 Mo (vecteurs 99 Mo + index HNSW 206 Mo, divisés par deux), base ≈ 300 Mo.
- **Décision (J21)** : pas de migration tant que la base reste sous 700 Mo. La commande avertit à 700 Mo et alerte
  à 850 Mo ; la migration se fera alors avec une spec dédiée (mesure de la recherche avant et après).

## Ce qui protège la base et le jeu de test

- Contrôles avant d'écrire en base : 1 % de fichiers illisibles au plus, nombre de fiches à ± 10 % de la veille,
  coût sous le plafond. Garde-fou du build : jamais plus de la moitié des fiches supprimées d'un coup.
- L'archive n'est notée comme traitée qu'une fois la base à jour : un passage interrompu reprend le lendemain.
- `evals/questions.jsonl` n'est **jamais** modifié automatiquement : une fiche attendue qui disparaît déclenche une
  alerte, la question est corrigée à la main.
- Le dépôt est dans OneDrive : Windows refuse parfois de supprimer un dossier en cours de synchronisation. La
  commande ne supprime ni ne renomme aucun dossier (fichiers écrasés en place, version précédente copiée dans
  `data/processed.prec/`).
