# Revue de code du J20 (avant la mise en ligne du J25)

Relecture de `src/agent_admin/web/` (Python et `static/`) et de `src/agent_admin/agent/`, le 08/12/2026, au
commit de fin du J20. Ordre suivi : données personnelles, injection HTML, CSP et en-têtes, limites, erreurs,
service worker.

Gravité : **haute** (fuite ou faille), **moyenne** (défaut visible ou risque à la mise en ligne), **basse**
(amélioration).

## Corrigé au J20 (avec test)

| Gravité | Fichier:ligne | Constat | Correction |
|---|---|---|---|
| Haute | `web/retours.py:42` | Le filtre des numéros ne voyait pas « 06  12  34  56  78 » (deux espaces) ni « 06 - 12 - 34… » ; les espaces étant ensuite réduits, le numéro aurait été **enregistré en clair**. | Séparateurs de 0 à 3 caractères (espaces, points, tirets) ; 3 cas ajoutés dans `tests/web/test_retours.py` (dont une date, qui reste intacte). |
| Moyenne | `static/conditions.html:31` | Les conditions ne disaient pas ce qui est gardé d'un avis ou d'un signalement. | Une ligne : avis, jour et fiche seulement, jamais la question ni la réponse ; numéros, e-mails et liens effacés (test dans `test_pwa.py`). |
| Basse | `static/app.css` | Bouton « Supprimer » de l'historique trop large sur le Honor (J19). | Bouton icône 🗑 48 × 48, `aria-label="Supprimer : [titre]"` (test JS). |

## Vérifié, sans défaut

- **Journal** : `/api/chat` et `/api/retour` n'écrivent que l'identifiant, le type, la fiche, le code HTTP ; en cas
  d'erreur, seulement le type de l'exception (le message pourrait contenir le commentaire). Journal d'accès
  d'uvicorn (IP) désactivé.
- **Retours** : aucune colonne question / réponse / IP / session / heure (test unitaire + test d'intégration sur
  Neon) ; champs inconnus refusés (`extra="forbid"`) ; commentaire ≤ 300 caractères, nettoyé avant écriture.
- **Historique local** : une seule clé `localStorage`, jamais la session ; le vote (oui/non) y est gardé pour ne pas
  revoter ; aucun envoi.
- **PDF et partage** : le bloc « Utile ? » est masqué à l'impression ; le texte partagé n'a jamais la question.
- **Injection HTML** : aucun `innerHTML` / `outerHTML` / `insertAdjacentHTML` / `eval` (test) ; tout le texte de
  l'API passe par `textContent`.
- **CSP et en-têtes** : inchangés (`default-src 'self'`, `frame-ancestors 'none'`, `nosniff`, `same-origin`) ;
  aucun script ni style en ligne (test).
- **Limites** : questions 10/min et 100/jour ; retours sur un compteur séparé, 20/jour ; taille du corps limitée
  par le middleware existant ; garde-fou budget.
- **Service worker** : réseau d'abord, `/api/*` jamais intercepté, `sw.js` servi en `no-cache`. Aucun fichier
  statique ajouté au J20, donc `CACHE` reste `mes-demarches-v1`.
- **Agent** : chiffres vérifiés contre la fiche (`verify.py`) ; bandeau d'urgence, orientation et « Où aller »
  construits par le code. Q047 : le 0 800 112 112 figure dans F1524 et F33954 (numéro de **rappel** des secours) ;
  la réponse C8 le présente ainsi, rien d'inventé.
- **Secrets** : `git grep` sur `sk-`, `postgresql://`, `MISTRAL_API_KEY=` → seulement `.env.example`
  (`a_remplir`) et de fausses valeurs dans les tests ; `.env`, `data/`, `scratch/` non suivis.
- **Caractère 0x08** : absent de `src/` et `tests/`.

## Reporté (J25, mise en ligne)

| Gravité | Fichier:ligne | Constat | À faire |
|---|---|---|---|
| Moyenne | `web/app.py:312` (et `/api/chat`) | Derrière un proxy (hébergeur), `request.client.host` sera l'adresse du proxy : tous les usagers partageraient les limites par IP. | ✅ **Fait au J25 (code et tests)** : `client_ip` (`web/limits.py`), dernière entrée de `X-Forwarded-For` si `TRUST_PROXY_HEADERS=1` (doc Koyeb : le proxy ajoute l'IP à la fin) ; uvicorn `--no-proxy-headers`. **Vérification en ligne à faire** chez l'hébergeur retenu (mise en ligne reportée). |
| Moyenne | `web/retours.sql` | Pas de durée de conservation des retours. | ✅ **Fait au J24** : 12 mois (`RETENTION_MONTHS`), purge quotidienne par `maj`, écrit dans les pages. |
| Basse | `web/retours.py:42` | Le filtre ne voit pas un numéro écrit en lettres (« zéro six douze… ») ni un code postal (5 chiffres, gardé exprès). | Accepté : l'aide à l'écran demande de n'écrire aucun numéro ; relecture humaine des signalements. |
| Basse | `web/retours.py:141` | Une connexion Neon par retour (≈ 1 s, dans un thread). | Suffisant au palier 1 ; pool de connexions si le volume augmente. |
| Basse | `web/app.py:110` | `subprocess.run` sans `check` (lecture du commit) : voulu, un échec donne « inconnu ». | Rien. |

## Style (ruff, lancé une fois avec `uvx`, non ajouté au projet)

66 remarques, aucune de correction : 22 imports non triés, 13 concaténations implicites dans des listes (toutes
voulues, vérifiées une par une : pas de virgule oubliée), 7 imports inutilisés dans les tests, 7
`ValueError` au lieu de `TypeError`, 6 `noqa` inutiles pour ruff (utiles pour flake8), divers mineurs. Pas
corrigées au J20 (diff sans valeur pour l'usager) ; à reprendre si un outil de style est adopté.
