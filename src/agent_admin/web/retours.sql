-- Retours des usagers (J20) : « Utile ? » et « Signaler une erreur ».
-- Aucune donnée personnelle : ni question, ni réponse, ni adresse IP, ni session, ni heure (jour seulement).
CREATE TABLE IF NOT EXISTS retours (
  id             bigserial PRIMARY KEY,
  jour           date    NOT NULL,
  type           text    NOT NULL CHECK (type IN ('utile', 'signalement')),
  utile          boolean,
  categorie      text,
  commentaire    text    CHECK (commentaire IS NULL OR char_length(commentaire) <= 300),
  fiche          text,
  kind           text    NOT NULL,
  aidant         boolean NOT NULL DEFAULT false,
  historique     boolean NOT NULL DEFAULT false,
  prompt_version text    NOT NULL,
  commit         text    NOT NULL
);
