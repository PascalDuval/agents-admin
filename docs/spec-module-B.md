# Spec – Module B : découpage, embeddings et recherche

À lire avec `AGENTS.md`, `docs/donnees.md` (recommandation de découpage) et `docs/spec-module-A.md` (format de `fiches.jsonl`).
Couvre deux séances : **J5** (découpage + embeddings + chargement) et **J6** (recherche hybride + reformulation).

## Objectif

À partir de `data/processed/fiches.jsonl`, produire des morceaux de texte (chunks) autonomes et bien contextualisés, les vectoriser avec `mistral-embed`, les stocker dans PostgreSQL + pgvector, puis offrir une fonction `search(question)` qui renvoie les fiches les plus pertinentes avec leurs meilleurs extraits.

## Prérequis

- Base PostgreSQL avec l'extension `vector` (choisie au J4 : Docker local ou base hébergée dans l'UE). Connexion via `DATABASE_URL` dans `.env` (à ajouter aussi dans `.env.example`).
- Nouvelles dépendances : `psycopg[binary]` (v3) et `pgvector`. Rien d'autre sans besoin démontré.

---

## Partie 1 (J5) : découpage

### Règles (reprises de docs/donnees.md)

1. **Un morceau « résumé » par fiche** : titre + description + introduction + avertissements (actualités). Type `resume`.
2. **Fiche Question-réponse de moins de ~800 mots** : un seul morceau. Type `qr`.
3. **Sinon, unité de base = le chapitre**, dans le contexte de sa situation. Type `chapitre`.
4. **Chapitre de plus de ~600 mots** : découpé par `cas` (récursivement pour les cas imbriqués), puis par paragraphes en dernier recours. Types `cas` ou `paragraphe`.
5. **Cible** : 150 à 800 mots par morceau ; **plafond dur** : ~1 500 tokens estimés (estimation : nombre de mots x 1,4). Aucun morceau ne doit dépasser le plafond.
6. **Petits morceaux** (< 40 mots, par exemple un encadré isolé) : fusionnés avec leur voisin du même parent plutôt que laissés seuls.
7. **En-tête de contexte en tête de chaque morceau**, chemin lisible séparé par « > » :
   `Carte d'identité d'un majeur : première demande > En France > Préparer les documents à présenter > Vous avez un passeport périmé > Date d'expiration : moins de 5 ans`
   Si un noeud porte une `condition` lisible (module A), l'ajouter entre parenthèses après son titre.
8. **Doublons entre onglets conservés** : leurs en-têtes (« En France » / « À l'étranger ») les rendent distincts.
9. Le texte envoyé à l'embedding = en-tête + saut de ligne + texte du morceau.

### Identifiant et empreinte

- `id` du morceau : `<ID fiche>#<numéro d'ordre sur 4 chiffres>`, par exemple `F1341#0007`.
- `hash` : SHA-256 du texte complet (en-tête compris). Sert à ne revectoriser que les morceaux modifiés (mise à jour quotidienne, J21).

### Code

- `index/chunking.py` : fonction pure `chunk_fiche(fiche: dict) -> list[Chunk]`, sans réseau ni base.
- `index/models.py` : dataclasses `Chunk` (id, fiche_id, ordre, type, chemin, texte, nb_mots, hash, services, references) et `SearchResult`.

---

## Partie 1 (suite, J5) : base de données et embeddings

### Schéma (`index/schema.sql`, appliqué par `index init`)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS fiches (
  id            text PRIMARY KEY,
  titre         text NOT NULL,
  type          text NOT NULL,
  url           text NOT NULL,
  date_maj      date NOT NULL,
  theme         text,
  description   text,
  source_archive text,
  date_archive  date
);

CREATE TABLE IF NOT EXISTS chunks (
  id         text PRIMARY KEY,          -- F1341#0007
  fiche_id   text NOT NULL REFERENCES fiches(id) ON DELETE CASCADE,
  ordre      int  NOT NULL,
  type       text NOT NULL,             -- resume | qr | chapitre | cas | paragraphe
  chemin     text NOT NULL,             -- en-tête lisible
  texte      text NOT NULL,             -- en-tête + texte, tel qu'envoyé à l'embedding
  nb_mots    int  NOT NULL,
  services   jsonb,
  refs       jsonb,
  hash       text NOT NULL,
  embedding  vector(1024),
  tsv        tsvector GENERATED ALWAYS AS (to_tsvector('french', texte)) STORED
);

CREATE INDEX IF NOT EXISTS chunks_fiche_idx ON chunks (fiche_id);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx   ON chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS chunks_emb_idx   ON chunks USING hnsw (embedding vector_cosine_ops);
```

### Embeddings

- Via `llm.embed(texts)` (client unique, `MODEL_EMBED = mistral-embed`, vecteurs de 1 024 dimensions).
- Par lots : 32 textes par appel par défaut (paramètre `--batch`).
- Réessais automatiques avec attente croissante sur les erreurs 429 (limite de débit) et 5xx ; arrêt propre après 5 échecs consécutifs, avec un message clair.
- **Incrémental** : un morceau dont le `hash` est déjà en base avec un embedding n'est pas revectorisé. Les morceaux des fiches disparues sont supprimés.
- Reprise : si le traitement s'arrête en cours, relancer la commande reprend là où il en était (grâce au point précédent).

### Ligne de commande

```
uv run python -m agent_admin.index init                 # crée les tables
uv run python -m agent_admin.index build --limit 50     # essai sur 50 fiches
uv run python -m agent_admin.index build                # tout le corpus
uv run python -m agent_admin.index stats                # nb fiches, nb morceaux par type, taille moyenne, morceaux sans embedding
```

`build` affiche à la fin : fiches traitées, morceaux créés, modifiés, inchangés et supprimés, nombre de tokens estimé et coût estimé (0,10 $ par million de tokens).

---

## Partie 2 (J6) : recherche

### Étape 1 – Reformulation de la question (Mistral Small)

`index/reformulate.py`, fonction `reformulate(question) -> Reformulation`.

Appel à `MODEL_SMALL` en mode JSON, qui renvoie :

```json
{
  "question_corrigee": "Il y a une erreur dans mon relevé de carrière sur Info-Retraite, comment la faire rectifier ?",
  "requete_recherche": "rectifier relevé de carrière retraite erreur régularisation périodes justificatifs perdus",
  "pour_un_proche": false
}
```

- `question_corrigee` : fautes de frappe et d'orthographe corrigées, sens inchangé.
- `requete_recherche` : mots-clés en vocabulaire administratif (« bruit la nuit » → « troubles de voisinage tapage nocturne »).
- `pour_un_proche` : vrai si la question est posée pour quelqu'un d'autre (« ma mère », « mon père », « la personne que j'accompagne »). Sert au mode aidant du module C.
- En cas d'échec (erreur réseau, JSON invalide) : on continue avec la question brute, sans planter.

### Étape 2 – Deux recherches en parallèle

- **Vectorielle** : embedding de `question_corrigee`, 30 morceaux les plus proches (distance cosinus).
- **Plein texte** : `websearch_to_tsquery('french', requete_recherche)` sur `tsv`, 30 morceaux les mieux classés (`ts_rank`).

### Étape 3 – Fusion des classements

Fusion par rang réciproque (RRF) : score d'un morceau = somme sur les deux listes de `1 / (60 + rang)`. Fonction pure `rrf(listes, k=60)`.

### Étape 4 – Regroupement par fiche

- Score d'une fiche = meilleur score de ses morceaux.
- On renvoie les **5 meilleures fiches** (paramètre `k`), chacune avec ses **3 meilleurs morceaux** au plus.
- Évite qu'une seule fiche occupe tous les résultats (doublons entre onglets).

### Résultat

```python
@dataclass
class SearchResult:
    fiche_id: str
    titre: str
    url: str
    date_maj: date
    score: float
    extraits: list[Chunk]   # 1 à 3 morceaux, du plus pertinent au moins pertinent
```

Fonction publique : `search(question: str, k: int = 5) -> tuple[Reformulation, list[SearchResult]]`.

### Ligne de commande

```
uv run python -m agent_admin.index search "Mon voisin fait du bruit la nuit, que faire ?"
```

Affiche la reformulation, puis les 5 fiches (ID, titre, score) avec le chemin de leurs extraits.

---

## Tests (`tests/index/`)

Sans réseau ni base pour les tests unitaires (client Mistral simulé) :

1. F1341 (fixture du module A) : un morceau `resume` ; les deux onglets donnent des morceaux distincts ; l'en-tête suit le format « Titre > Situation > Chapitre > Cas ».
2. Un chapitre long est découpé par cas ; aucun morceau ne dépasse le plafond de tokens.
3. F11601 (question-réponse courte) : un seul morceau `qr` (+ le résumé).
4. Petits morceaux fusionnés ; identifiants `F…#0001` continus et stables d'une exécution à l'autre.
5. `hash` identique pour un texte identique, différent sinon.
6. `rrf` : un morceau bien classé dans les deux listes passe devant un morceau présent dans une seule.
7. Regroupement : au plus 3 extraits par fiche, au plus k fiches, triées par score.
8. `reformulate` : JSON valide correctement lu ; JSON invalide ou erreur réseau → question brute, sans exception.

Tests d'intégration marqués `@pytest.mark.integration`, ignorés si `DATABASE_URL` est absent : `init` crée les tables ; `build --limit 5` puis `search` renvoie des résultats.

## Critères d'acceptation

**J5**
- `uv run pytest` passe.
- `build` sur tout le corpus : toutes les fiches présentes en base, 0 morceau sans embedding, coût estimé de l'ordre de 1 $ ou moins.
- `stats` cohérent : un résumé par fiche, taille moyenne des morceaux dans la cible.
- Relancer `build` immédiatement : 0 morceau revectorisé.

**J6**
- Rejouer les 4 questions de `evals/questions_brouillon.md` : la bonne fiche apparaît dans les 5 résultats pour le déménagement, le bruit de voisinage et l'aide au logement de la mère ; noter le résultat pour la question retraite.
- Temps de réponse de `search` (reformulation comprise) : quelques secondes au plus.

## Hors périmètre

Génération de la réponse et citations (module C), annuaire (module D), évaluation chiffrée sur le jeu de test (module F, J9), mise à jour quotidienne automatisée (J21).

---

## Mesures réelles (J5, 02/12/2026)

- 2 910 fiches → 25 406 morceaux (chapitre 17 343, cas 3 725, résumé 2 910, qr 864, paragraphe 564), 225 mots en moyenne, 815 mots au maximum.
- Coût du build complet : environ 0,77 $ (7,7 millions de tokens estimés).
- Taille de la base Neon après le build : **429 Mo**, dont environ la moitié pour les index (surtout HNSW). Limite de l'offre gratuite Neon : 1 Go par projet.
- Si la place vient à manquer (mises à jour quotidiennes, J21) : passer les vecteurs en demi-précision (`halfvec(1024)` de pgvector), ce qui divise environ par deux la place des vecteurs et de leur index. Non fait pour l'instant.
- Fusion des petits morceaux : l'en-tête garde le chemin commun puis les titres fusionnés, séparés par « / ».

## J10 – mesures

- Reformulation v2 : champs `titre_ideal`, `situation_personne`, `besoin_aidant` (facultatifs), utilisés par le reclassement.
- Reclassement par Mistral Small (`index/rerank.py`) sur les 20 premières fiches, activé par défaut dans `search()` (`enable_rerank=True`) ; en cas d'erreur, ordre d'origine.
- Mesures (détail dans `docs/reprise/journal_sessions.md`) : 93,3 % et 95,6 % en top 5, aidant 83,3 %, normal 100 %. Latence 2,3 à 4,0 s. Sans reclassement, à reformulations identiques : 82,2 %.
- Options de recherche : `SearchOptions` (`rerank`, actif par défaut ; `--options aucune` pour le désactiver).
- Évaluation : `--cache-reformulation` (mêmes reformulations d'une mesure à l'autre), rappel@20 (colonne du rapport), `--reference` (comparaison avec une référence choisie).
- Reste à faire : RRF pondérée et mesures des champs d'aidant (§ 12 point 2), `aucune_pertinente` dans le rapport. Réglages plein texte (étape 4) en réserve, non prioritaires.
