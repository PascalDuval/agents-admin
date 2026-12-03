# Maquette de la PWA (palier 1)

Description textuelle de la maquette dessinée dans le document de specs d'origine (le visuel n'est pas exportable). Les textes sont des exemples.

## Écran 1 – Choisir (accueil)
- En-tête : « Mes démarches » ; interrupteur « J'aide quelqu'un ».
- Titre : « Que voulez-vous faire ? »
- Grille de 6 tuiles (icône + libellé) : Je déménage · J'ai perdu mon emploi · Mes papiers · La CAF · Je m'occupe d'un proche · Autre sujet.
- Gros bouton rond micro « Appuyez pour parler » (élément le plus visible).
- En bas : champ « Écrire ma question ».
- Pied : « Vous parlez à une IA · Conditions d'utilisation ».

## Écran 2 – Comprendre (réponse)
- Bulle avec la question de l'utilisateur.
- Réponse en une phrase, en gras. Bouton « 🔊 Écouter » toujours visible.
- 3 à 5 étapes numérotées.
- « Plus de détails ▾ » (replié : pièces, coût, délai).
- « Source : Service-Public.fr — fiche « … » — mise à jour le jj/mm/aaaa ».
- Boutons : « Ma checklist » · « Envoyer ».
- « Utile ? Oui / Non » · lien « Signaler une erreur ».

## Écran 3 – Agir (checklist)
- Liste de cases à cocher (étapes et pièces).
- Bloc « Où aller ? » : guichet compétent (ex. mairie), adresse, horaires, boutons « Appeler » · « Itinéraire » (module D, API Annuaire).
- « Télécharger en PDF » · « Envoyer à quelqu'un » (menu de partage Android : SMS, WhatsApp, mail, via Web Share API).

## Règles de design
Texte ≥ 18 px ; zones tactiles ≥ 48 px ; contrastes RGAA ; jamais l'info portée par la seule couleur ; 2 niveaux de navigation max ; léger (4G faible, vieux téléphone) ; hors-ligne pour les dernières réponses et checklists ; sans compte ; voix : Web Speech API, Voxtral en secours.
