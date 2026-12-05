# Règle d'orientation (conception, branchement au J15)

Quand l'agent doit orienter l'usager plutôt que répondre à partir d'une fiche.
Pas de code au J10 : cette règle servira au J15 (réponse et orientation).

## Quand orienter

- `aucune_pertinente` vrai (reclassement, J10 étape 3), ou meilleure fiche jugée hors sujet.
- Question hors périmètre : litige personnel, urgence, question juridique pointue, demande de faire la démarche à la place de l'usager.

## Ordre de la réponse

1. **Urgence** : numéros d'urgence d'abord, avant toute autre information.
   - 17 (police), 112 (urgence européenne), SMS au 114 (personnes sourdes ou malentendantes), 115 (sans-abri), 3919 (violences conjugales).
2. **Sinon** : orienter vers le service compétent trouvé avec les API Annuaire et Compétence géographique (J14).
3. **En dernier recours** : France Services (accompagnement gratuit, en personne).

## Ce que l'agent ne fait pas

- Pas de conseil juridique personnalisé.
- Pas de démarche effectuée à la place de l'usager.
- Pas de conservation de données personnelles au palier 1.
