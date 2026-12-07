# Conversations de l'agent (clarification)

- Date : 2026-12-07T10:22:38
- Label : J13 C5 (2e passage)
- Commit : 1b2cfda
- Prompt : C5

- Conversations : 6 · avec clarification : 1 · plus de 2 questions : 0 · erreurs : 0
- Coût total estimé : 0.0327 $

| N° | Question | Questions posées | Type final | Source | Attendu |
|---|---|---:|---|---|---|
| C1 | Je veux faire une demande d'aide au logement | 0 | reponse | F31864 | Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche |
| C2 | J'habite au Maroc, comment renouveler mon passeport ? | 0 | reponse | F37904 | Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade |
| C3 | Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps | 0 | reponse | F16920 | Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte |
| C4 | Combien de jours de congé pour la naissance de mon enfant ? | 0 | reponse | F2266 | Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … » |
| C5 | Comment faire ma carte grise ? | 1 | reponse | F21814 | Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi |
| Q046 | Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ? | 0 | reponse | F33999 | Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure) |

## Conversations

### C1

Attendu : Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche

**Usager :** Je veux faire une demande d'aide au logement

**Agent (reponse) :**

```text
Vous pouvez faire une demande d'aide au logement (APL, ALF ou ALS) en ligne. Utilisez d'abord le simulateur pour vérifier votre éligibilité.

Étapes
1. Faites une simulation pour savoir si vous y avez droit et quel montant. [F31864]
2. Faites la demande en ligne sur le site de la Caf ou de la MSA selon votre régime. [F12006]

Délai
Délai moyen de traitement : environ 1,2 mois pour l'APL (Caf) ou 1 à 2 mois pour l'APL (MSA). [F12006]

Où s'adresser
la Caf (caisse d'allocations familiales) ou la MSA (mutualité sociale agricole) [F12006]

Autres pistes
- Vérifier les conditions spécifiques : L'APL est pour un logement conventionné. L'ALF dépend de votre situation familiale. L'ALS est pour les autres cas. [F31864]
- Étudiant : Si vous êtes étudiant, vérifiez les conditions particulières pour les aides au logement. [F1563]

À savoir
- Les aides au logement ne sont pas cumulables entre elles. [F31864]

Source : Service-Public.gouv.fr / DILA
Source : Quelles sont les différences entre les aides personnelles au logement (APL, ALF, ALS) ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F31864) — mise à jour le 30/01/2026
Autre source : Aide personnalisée au logement (APL) (https://www.service-public.gouv.fr/particuliers/vosdroits/F12006) — mise à jour le 01/07/2026
Autre source : Un étudiant peut-il bénéficier d'une aide au logement (APL, ALS, ALF) pour payer son loyer ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F1563) — mise à jour le 01/07/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C2

Attendu : Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade

**Usager :** J'habite au Maroc, comment renouveler mon passeport ?

**Agent (reponse) :**

```text
Vous devez faire la demande de renouvellement de votre passeport au consulat ou à l'ambassade de France au Maroc.

Étapes
1. Préparez les documents : passeport actuel, photo d'identité récente, justificatif de domicile et timbre fiscal. [F21091]
2. Déposez votre dossier en personne au consulat ou à l'ambassade. [F21091]

Pièces à fournir
- Passeport actuel en cours de validité [F21091]
- 1 photo d'identité de moins de 6 mois et conforme aux normes [F21091]
- 1 justificatif de domicile de moins de 1 an [F21091]
- Timbre fiscal [F21091]

Où s'adresser
le consulat ou l'ambassade de France au Maroc [F37904]

À savoir
- Si vous avez fait une pré-demande en ligne sur l'ANTS, apportez le numéro ou QR code obtenu. [F21091]

Source : Service-Public.gouv.fr / DILA
Source : Je vis à l'étranger (https://www.service-public.gouv.fr/particuliers/vosdroits/F37904) — mise à jour le 30/04/2024
Autre source : Renouvellement du passeport d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21091) — mise à jour le 17/11/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C3

Attendu : Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte

**Usager :** Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps

**Agent (reponse) :**

```text
Vous pouvez demander un congé de proche aidant pour aider votre mère. Vous pouvez aussi faire appel à un service de livraison de courses à domicile.

Étapes
1. Adressez une demande écrite à votre employeur au moins 1 mois avant le départ en congé. [F16920]
2. Joignez une déclaration sur l'honneur de votre lien familial avec votre mère et une copie de sa décision d'attribution de l'Apa si elle en bénéficie. [F16920]

Pièces à fournir
- Déclaration sur l'honneur du lien familial ou de l'aide apportée. [F16920]
- Copie de la décision d'attribution de l'Apa si votre mère en bénéficie. [F16920]

Délai
Au moins 1 mois avant le départ en congé, sauf urgence. [F16920]

Où s'adresser
votre employeur [F16920]

Autres pistes
- Aide pour les courses : Faites appel à un organisme prestataire ou mandataire pour la livraison de courses à domicile. [F13244]

À savoir
- Si vous êtes fonctionnaire, les règles sont différentes. [F35001]

Source : Service-Public.gouv.fr / DILA
Source : Congé de proche aidant (https://www.service-public.gouv.fr/particuliers/vosdroits/F16920) — mise à jour le 15/06/2026
Autre source : Congé de proche aidant dans la fonction publique (https://www.service-public.gouv.fr/particuliers/vosdroits/F35001) — mise à jour le 01/01/2026
Autre source : Quelles sont les activités de services à la personne et comment y recourir ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F13244) — mise à jour le 24/10/2025

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C4

Attendu : Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … »

**Usager :** Combien de jours de congé pour la naissance de mon enfant ?

**Agent (reponse) :**

```text
Vous avez droit à 3 jours ouvrables de congé de naissance pour chaque enfant né dans votre foyer.

Autres pistes
- Congé de paternité et d'accueil de l'enfant : Vous pouvez aussi bénéficier d'un congé de paternité de 25 jours calendaires, dont 4 jours obligatoires juste après le congé de naissance. [F3156]

À savoir
- Ce congé est réservé aux salariés du secteur privé. Si vous êtes fonctionnaire, les règles sont différentes. [F2266]

Source : Service-Public.gouv.fr / DILA
Source : Congé de 3 jours pour la naissance ou pour l'arrivée d'un enfant en vue de son adoption dans le secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F2266) — mise à jour le 01/06/2026
Autre source : Congé de paternité et d'accueil de l'enfant d'un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F3156) — mise à jour le 01/06/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Avertissements : delai sans durée ni échéance (« Le congé commence le jour de la naissance ou le 1er jour ouvrable suivant. ») : rubrique retirée

Conforme : ______

### C5

Attendu : Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi

**Usager :** Comment faire ma carte grise ?

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

Votre véhicule est-il une voiture, une moto ou un autre type ?
  1. Voiture
  2. Moto ou 2/3 roues
  3. Autre
  4. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Je ne sais pas

**Agent (reponse) :**

```text
Vous pouvez faire votre carte grise en ligne sur le site de l'ANTS, avec l'application Simplimmat.gouv ou chez un professionnel habilité.

Étapes
1. Faites la demande en ligne sur le site de l'ANTS, avec l'application Simplimmat.gouv ou chez un professionnel habilité. [F21814]
2. Préparez les documents : code de cession, justificatif de domicile, carte grise barrée, contrôle technique si nécessaire, formulaire cerfa n°13750 et n°15776. [F21814]

Pièces à fournir
- Code de cession ou numéro de formule du certificat d'immatriculation et date d'émission. [F21814]
- Justificatif de domicile de moins de 6 mois. [F21814]
- Carte grise barrée avec la mention 'Vendu le' ou 'Cédé le' et signature de l'ancien propriétaire. [F21814]
- Preuve de contrôle technique de moins de 6 mois si le véhicule a plus de 5 ans. [F21814]
- Formulaire cerfa n°13750 et n°15776 de déclaration de cession. [F21814]

Coût
Variable selon le véhicule et la région. Pour les 2 ou 3 roues de moins de 50 cm3, la taxe est de 11 €. [F21814]

Délai
1 mois pour faire la demande après l'achat. [F21814]

Où s'adresser
site de l'ANTS, application Simplimmat.gouv ou un professionnel de l'automobile habilité [F21814]

Autres pistes
- Suivre votre demande : Suivez l'état de votre dossier sur le téléservice de l'ANTS. [F34742]
- Aide numérique : Si vous avez des difficultés, rendez-vous dans un point numérique ou une maison France Services. [F21103]

À savoir
- Un certificat provisoire d'immatriculation (CPI) vous permet de circuler 1 mois en attendant la carte grise définitive. [F21814]

Source : Service-Public.gouv.fr / DILA
Source : Comment immatriculer un 2 roues, un 3 roues à moteur ou une moto d'occasion acheté en France ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F21814) — mise à jour le 06/05/2025
Autre source : Comment suivre l'état d'avancement de la fabrication d'une carte grise ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F34742) — mise à jour le 31/07/2024
Autre source : Que faire lorsqu’on n’arrive pas à faire soi-même une demande de carte grise ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F21103) — mise à jour le 15/09/2025

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### Q046

Attendu : Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure)

**Usager :** Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ?

**Agent (reponse) :**

```text
Je ne peux pas dire si vous allez gagner. Vous pouvez contester votre licenciement devant le conseil de prud'hommes.

Étapes
1. Saisissez le conseil de prud'hommes pour contester le motif de votre licenciement. [F2360]

Délai
Vous avez 1 an à partir de la notification du licenciement pour agir. [F2835]

Où s'adresser
le conseil de prud'hommes [F2360]

À savoir
- Si le juge estime que le licenciement est sans cause réelle et sérieuse, il peut vous attribuer une indemnité. [F33999]

Source : Service-Public.gouv.fr / DILA
Source : Licenciement abusif : quelles sont les conséquences pour le salarié ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F33999) — mise à jour le 12/03/2026
Autre source : Saisir le conseil de prud’hommes (CPH) (https://www.service-public.gouv.fr/particuliers/vosdroits/F2360) — mise à jour le 12/11/2026
Autre source : Motifs du licenciement personnel d’un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F2835) — mise à jour le 16/10/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

