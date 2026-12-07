# Spec module D – Outil Annuaire : le guichet compétent (J14)

Rédigée le 07/12/2026. À donner à Claude Code avec AGENTS.md, `docs/donnees.md`, `docs/orientation.md` et `docs/spec-module-C.md`.
**Portée J14** : l'outil Annuaire et son appel par l'agent quand l'usager demande « où aller ». Le branchement automatique en cas de réponse impossible est au **J15**.

## 1. Objectif

Pour une commune donnée (nom ou code postal) et un type de guichet (mairie, Caf, CPAM, France Services…), donner **le guichet compétent pour cette commune** (pas seulement le plus proche) avec son adresse, son téléphone, ses horaires et son site.

## 2. Les trois API (ouvertes, gratuites, sans clé)

1. **API Découpage administratif** (`https://geo.api.gouv.fr`) : nom de commune ou code postal → code INSEE.
   - ex. `GET /communes?codePostal=69003&fields=nom,code,codesPostaux,codeDepartement` ; `GET /communes?nom=Nantua&fields=nom,code,codeDepartement&boost=population&limit=5`.
   - Un code postal peut couvrir plusieurs communes, et un nom exister dans plusieurs départements → renvoyer la liste et laisser l'agent demander laquelle (clarification du J13, avec le département dans le libellé du choix).
   - Attention aux villes à arrondissements (Paris 75056, Lyon 69123, Marseille 13055) : regarder ce que renvoient les deux API suivantes et choisir le bon code (commune ou arrondissement).
2. **API Annuaire – compétence géographique des services locaux** (Opendatasoft, jeu `api-lannuaire-administration-locale-competence-geographique`) : code INSEE + code pivot → identifiant(s) du ou des guichets compétents.
3. **API Annuaire de l'administration et des services publics** (jeu `api-lannuaire-administration`) : identifiant → nom, adresse, téléphone, horaires, site, coordonnées GPS.
   - Base : `https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/<jeu>/records` avec `where=`, `select=`, `limit=` (ex. de la doc DILA : `where=code_insee_commune LIKE "33063" and (pivot LIKE "mairie" …)`).

**Avant de coder** : interroger chaque API (gratuit) et noter dans `docs/donnees.md` (section « API Annuaire ») les **noms exacts des champs** (identifiant du service, pivot / `type_service_local`, adresse, téléphone, `plage_ouverture` ou équivalent, site internet), avec 2 ou 3 réponses brutes en exemple (`tests/fixtures/annuaire/`). Ne pas deviner les champs.

## 3. D'où vient le type de guichet (code pivot)

- Les fiches DILA contiennent `QuiPeutMAider/PivotLocal` (voir `docs/donnees.md`) : le module A ne le garde pas aujourd'hui (`fiches.jsonl` n'a aucun pivot).
- **Ajouter à l'ingestion** un champ `pivots_locaux` (liste de codes pivot, ex. `["mairie"]`) par fiche ; recharger la table `fiches` (nouvelle colonne, **sans** refaire les embeddings) ; tests sur les fixtures existantes (F1341…).
- Dans la réponse de l'agent (module C), `ou_sadresser` reste le texte de la fiche ; le **code pivot** vient des données (fiche principale), jamais du modèle.
- Petite table de correspondance dans le code pour les demandes libres de l'usager (« la Caf », « la sécu », « le pôle emploi ») → code pivot (`caf`, `cpam`, `pole_emploi` / France Travail selon le code réel, `france_services`…), vérifiée contre la liste officielle des codes pivot (PDF DILA « Liste des types d'organismes »).

## 4. Module (`src/agent_admin/tools/annuaire.py`)

```python
def trouver_communes(saisie: str) -> list[Commune]        # nom ou code postal -> communes (code INSEE, nom, département)
def guichets_competents(code_insee: str, pivot: str) -> list[Guichet]
```
- `Guichet` : nom, adresse (lignes, code postal, ville), téléphone, horaires lisibles (« lundi 8 h 30 – 12 h, 13 h 30 – 17 h »), site, URL de la fiche sur lannuaire.service-public.gouv.fr, date de mise à jour si disponible.
- Client HTTP `httpx` avec délai 5 s, 2 nouveaux essais, en-tête `User-Agent` explicite.
- **Cache** : fichier SQLite ou JSON dans `data/cache/annuaire/` (non versionné), durée de vie 7 jours (l'annuaire est mis à jour chaque jour ouvré, une semaine suffit au palier 1).
- Erreurs (API indisponible, aucun guichet) → liste vide + message clair ; l'agent oriente alors vers France Services (si elle aussi est introuvable : lien vers lannuaire.service-public.gouv.fr).
- Aucune donnée personnelle : seule la commune est envoyée aux API ; rien n'est journalisé avec la question.
- Mention de licence dans la réponse : « Annuaire : Service-Public.gouv.fr / DILA ».

## 5. Branchement dans l'agent (J14)

- Si la question contient une commune ou un code postal **et** demande où aller (« où », « adresse », « horaires », « près de chez moi », ou la réponse a un `ou_sadresser`), l'agent appelle l'outil avec le pivot de la fiche principale.
- Si la commune manque : **une** question de clarification « Dans quelle commune habitez-vous ? » (saisie libre, pas de choix), qui compte dans la limite du J13.
- Le bloc « Où aller » est construit par le code (pas par le modèle) : nom, adresse, téléphone, horaires, lien ; au plus 2 guichets.
- CLI : `python -m agent_admin.agent --commune "Nantua" "Où refaire ma carte d'identité ?"` et `python -m agent_admin.tools.annuaire "69003" mairie` (test manuel de l'outil).

## 6. Tests (aucun appel réseau dans `uv run pytest`)

Réponses des API simulées à partir des fixtures : commune unique, code postal à plusieurs communes, nom ambigu, arrondissement (Paris/Lyon/Marseille), pivot inconnu, aucun guichet, API en erreur, cache (2e appel sans réseau, expiration), mise en forme des horaires, correspondance des demandes libres. Ingestion : `pivots_locaux` extraits. Un test `integration` (marqueur existant) interroge les vraies API pour une commune.

## 7. Mesure du J14

`evals/questions_J14_annuaire.md` (hors `questions.jsonl`), 6 cas joués de bout en bout et vérifiés à la main sur lannuaire.service-public.gouv.fr :
1. carte d'identité, Nantua (01) → mairie ;
2. aide au logement, 69003 (Lyon 3e) → Caf du Rhône ;
3. remboursement de soins, Brest → CPAM du Finistère ;
4. « je ne sais pas faire en ligne », une petite commune rurale → France Services compétente ;
5. code postal à plusieurs communes → question « laquelle ? » ;
6. commune inexistante → message clair, pas d'invention.

## 8. Critères de fin du J14

- 6/6 cas conformes (adresse et horaires identiques au site de l'annuaire) ; aucune adresse inventée.
- `uv run pytest` vert ; `docs/donnees.md` (champs des API), README, AGENTS.md (nouvel outil, cache) et journal mis à jour.
- Commit : « J14 : outil Annuaire (guichet compétent) ».

## 9. Préparé pour le J15 (ne pas coder maintenant)

Quand aucune fiche ne convient, quand le reclassement dit `aucune_pertinente`, ou pour une question hors périmètre : orienter avec cet outil (organisme concerné si on le connaît, sinon France Services), selon `docs/orientation.md`.
