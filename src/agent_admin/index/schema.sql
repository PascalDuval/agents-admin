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

-- J14 : codes pivot de l'Annuaire (« Où s'adresser » et « Qui peut m'aider »)
ALTER TABLE fiches ADD COLUMN IF NOT EXISTS pivots_locaux text[] NOT NULL DEFAULT '{}';
ALTER TABLE fiches ADD COLUMN IF NOT EXISTS pivots_aide   text[] NOT NULL DEFAULT '{}';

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
