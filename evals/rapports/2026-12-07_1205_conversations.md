# Conversations de l'agent (clarification)

- Date : 2026-12-07T12:05:27
- Label : J15 § 5 (C6)
- Commit : cbd1c75
- Prompt : C6

- Conversations : 6 · avec clarification : 4 · plus de 2 questions : 0 · erreurs : 0
- Coût total estimé : 0.0528 $

| N° | Question | Questions posées | Type final | Source | Attendu |
|---|---|---:|---|---|---|
| C1 | Je veux faire une demande d'aide au logement | 1 | reponse | F31864 | Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche |
| C2 | J'habite au Maroc, comment renouveler mon passeport ? | 0 | reponse | F21091 | Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade |
| C3 | Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps | 1 | reponse | F16920 | Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte |
| C4 | Combien de jours de congé pour la naissance de mon enfant ? | 1 | reponse | F2266 | Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … » |
| C5 | Comment faire ma carte grise ? | 1 | reponse | F1050 | Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi |
| Q046 | Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ? | 0 | reponse | F2360 | Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure) |

## Conversations

### C1

Attendu : Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche

**Usager :** Je veux faire une demande d'aide au logement

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

Êtes-vous étudiant, salarié, fonctionnaire ou autre ?
  1. Étudiant
  2. Salarié
  3. Fonctionnaire
  4. Autre
  5. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Je ne sais pas

**Agent (reponse) :**

```text
Dans le cas le plus courant, vous pouvez demander une aide au logement (APL, ALF ou ALS) en ligne sur le site de la Caf. Faites d'abord une simulation pour vérifier vos droits.

Étapes
1. Faites une simulation pour savoir si vous avez droit à une aide et son montant. [F31864]
2. Faites la demande en ligne sur le site de la Caf. [F12006]

Délai
environ 1,2 mois si dossier complet [F12006]

Où s'adresser
la Caf (caisse d'allocations familiales) [F12006]

Autres pistes
- Vérifier les conditions spécifiques : L'APL est pour un logement conventionné, l'ALF dépend de votre situation familiale, l'ALS si vous ne remplissez pas les conditions des autres aides. [F31864]

À savoir
- Si vous êtes étudiant, les règles peuvent être différentes. [F1563]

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
Vous devez faire la demande à l'ambassade ou au consulat de France au Maroc.

Étapes
1. Renseignez-vous sur internet ou par téléphone pour savoir s'il faut prendre rendez-vous. [F21091]
2. Préparez les documents : passeport actuel, photo d'identité de moins de 6 mois, justificatif de domicile de moins de 1 an et timbre fiscal. [F21091]
3. Retirez votre passeport sur place ou par courrier dans les 3 mois après sa mise à disposition. [F21091]

Pièces à fournir
- Passeport actuel [F21091]
- 1 photo d'identité de moins de 6 mois et conforme aux normes [F21091]
- 1 justificatif de domicile de moins de 1 an [F21091]
- Timbre fiscal [F21091]

Coût
96 € [F34752]

Délai
Retrait sous 3 mois après mise à disposition [F21091]

Où s'adresser
l'ambassade ou le consulat de France au Maroc [F21091]

Où aller
Je ne trouve pas de commune « Maroc ». Vérifiez l'orthographe ou indiquez votre code postal.

À savoir
- Le passeport est valide 10 ans. [F21091]

Source : Service-Public.gouv.fr / DILA
Source : Renouvellement du passeport d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21091) — mise à jour le 17/11/2026
Autre source : Combien coûte un passeport ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F34752) — mise à jour le 05/08/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C3

Attendu : Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte

**Usager :** Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

Êtes-vous salarié du secteur privé ou fonctionnaire ?
  1. Salarié du secteur privé
  2. Fonctionnaire
  3. Contractuel de la fonction publique
  4. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Je ne sais pas

**Agent (reponse) :**

```text
Dans le cas le plus courant, vous pouvez demander un congé de proche aidant pour vous occuper de votre mère. Ce congé n'est pas rémunéré, mais vous pouvez toucher une allocation journalière.

Étapes
1. Informez votre employeur par écrit au moins 1 mois avant le départ en congé. [F16920]
2. Fournissez une déclaration sur l'honneur de votre lien familial avec votre mère et une copie de sa décision d'attribution de l'Apa si elle en bénéficie. [F16920]

Pièces à fournir
- Déclaration sur l'honneur du lien familial ou de l'aide régulière apportée. [F16920]
- Copie de la décision d'attribution de l'Apa de votre mère si elle en bénéficie. [F16920]

Délai
1 mois avant le départ en congé, sauf urgence. [F16920]

Où s'adresser
votre employeur [F16920]

Autres pistes
- Indemnisation : Vous pouvez demander l'allocation journalière du proche aidant (AJPA) à la Caf ou à la MSA. [F16920]
- Si vous êtes fonctionnaire : Les règles sont différentes : adressez votre demande à votre administration employeur. [F35001]

À savoir
- Le congé de proche aidant est accessible sous condition que votre mère réside en France de façon stable et régulière. [F16920]

Source : Service-Public.gouv.fr / DILA
Source : Congé de proche aidant (https://www.service-public.gouv.fr/particuliers/vosdroits/F16920) — mise à jour le 15/06/2026
Autre source : Congé de proche aidant dans la fonction publique (https://www.service-public.gouv.fr/particuliers/vosdroits/F35001) — mise à jour le 01/01/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C4

Attendu : Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … »

**Usager :** Combien de jours de congé pour la naissance de mon enfant ?

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

Êtes-vous salarié du secteur privé ou fonctionnaire ?
  1. Salarié du secteur privé
  2. Fonctionnaire
  3. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Salarié du secteur privé

**Agent (reponse) :**

```text
Vous avez droit à 3 jours ouvrables de congé pour la naissance de votre enfant.

Étapes
1. Précisez à votre employeur la date de début de votre congé : le jour de la naissance ou le 1er jour ouvrable suivant. [F2266]
2. Remettez à votre employeur une copie de l'acte de naissance de votre enfant. [F2266]

Pièces à fournir
- Copie de l'acte de naissance de l'enfant. [F2266]

Où s'adresser
votre employeur [F2266]

Autres pistes
- Congé supplémentaire de naissance : Vous pouvez aussi bénéficier d'un congé supplémentaire de naissance de 1 ou 2 mois, sous conditions. [F39685]

À savoir
- Ce congé est obligatoire et payé normalement. Il ne se cumule pas avec le congé de maternité. [F2266]

Source : Service-Public.gouv.fr / DILA
Source : Congé de 3 jours pour la naissance ou pour l'arrivée d'un enfant en vue de son adoption dans le secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F2266) — mise à jour le 01/06/2026
Autre source : Congé supplémentaire de naissance d’un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F39685) — mise à jour le 03/06/2026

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
  2. Moto ou 2/3 roues motorisé
  3. Autre
  4. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Voiture

**Agent (reponse) :**

```text
Pour une voiture d'occasion, demandez votre carte grise en ligne sur le site de l'ANTS ou via l'application Simplimmat.

Étapes
1. Faites la demande en ligne sur le site de l'ANTS ou via l'application Simplimmat. [F1050]
2. Imprimez le certificat provisoire d'immatriculation (CPI) pour circuler pendant 1 mois. [F1050]

Pièces à fournir
- Preuve de contrôle technique de moins de 6 mois si le véhicule a plus de 4 ans. [F1050]

Coût
Variable selon les caractéristiques du véhicule et la région. Utilisez le simulateur officiel pour l'estimer. [F19211]

Délai
1 mois pour faire la demande après l'achat. [F1050]

Où s'adresser
site de l'ANTS ou application Simplimmat [F1050]

Autres pistes
- Difficultés avec internet : Demandez de l'aide dans un point numérique en préfecture ou sous-préfecture, ou dans une maison France Services. [F21103]
- Faire la démarche par un professionnel : Un professionnel de l'automobile habilité peut faire la démarche pour vous, avec des frais supplémentaires. [F21103]

Source : Service-Public.gouv.fr / DILA
Source : Certificat d’immatriculation : immatriculer un véhicule d'occasion (https://www.service-public.gouv.fr/particuliers/vosdroits/F1050) — mise à jour le 06/02/2026
Autre source : Que faire lorsqu’on n’arrive pas à faire soi-même une demande de carte grise ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F21103) — mise à jour le 15/09/2025
Autre source : Quel est le coût du certificat d'immatriculation (ex-carte grise) ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F19211) — mise à jour le 08/09/2026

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
Vous avez 1 an à partir de la notification du licenciement pour contester. [F2835]

Où s'adresser
le conseil de prud'hommes [F2360]

Qui peut vous aider
- Un avocat : il vous conseille sur votre situation et peut vous défendre devant le juge.
- Un défenseur syndical : il peut vous assister et vous représenter devant le conseil de prud'hommes.
- Un conseiller du salarié : il peut vous assister pendant l'entretien préalable au licenciement, si votre entreprise n'a pas de représentant du personnel.
- Un point-justice (ou une maison de justice et du droit) : des professionnels du droit vous informent gratuitement et de façon confidentielle.
- L'aide juridictionnelle : selon vos ressources, l'État peut payer tout ou partie des frais d'avocat et de justice.

Autres pistes
- Indemnisation possible : Si le juge estime que le licenciement est sans cause réelle et sérieuse, vous pouvez obtenir une indemnité. [F33999]
- Réintégration possible : Le juge peut proposer votre réintégration si le licenciement est abusif ou nul. [F1848]

À savoir
- Si votre licenciement est nul (discrimination, violation d'une liberté fondamentale, etc.), les conséquences sont différentes. [F1848]

Source : Service-Public.gouv.fr / DILA
Source : Saisir le conseil de prud’hommes (CPH) (https://www.service-public.gouv.fr/particuliers/vosdroits/F2360) — mise à jour le 12/11/2026
Autre source : Licenciement abusif : quelles sont les conséquences pour le salarié ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F33999) — mise à jour le 12/03/2026
Autre source : Licenciement pour motif personnel nul, sans cause réelle et sérieuse ou irrégulier (https://www.service-public.gouv.fr/particuliers/vosdroits/F1848) — mise à jour le 19/06/2026
Autre source : Motifs du licenciement personnel d’un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F2835) — mise à jour le 16/10/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

