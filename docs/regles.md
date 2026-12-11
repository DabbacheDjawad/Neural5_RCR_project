# Règles de raisonnement (semaine 4)

_Fichier généré par `python scripts/doc_regles.py` à partir de `src/jurideazor/reasoning/rules.py` : ne pas modifier à la main._

## 1. Principe
Le moteur (`engine.py`) applique des règles **SI … ALORS …** à des **faits** par **chaînage avant** : il unifie les conditions d'une règle avec les faits connus, ajoute la conclusion comme nouveau fait, et recommence jusqu'à **saturation** (plus rien de nouveau). Chaque fait dérivé garde sa **preuve** (règle + faits utilisés), ce qui donne la trace affichée par `python scripts/ask.py "..." --trace`. Les règles qui utilisent une **négation par l'échec** (NON …) sont rangées par **strates** : on finit de calculer ce qu'elles nient avant de les appliquer.

Le modèle de langage ne décide jamais quelle version d'un article est en vigueur : les **règles** le décident, le modèle **rédige** à partir du dossier qu'elles produisent, puis `verify.py` contrôle la réponse (citations, nombres, articles abrogés).

## 2. Vocabulaire

| Prédicat | Arité | Statut | Sens |
|---|---|---|---|
| `texte` | 6 | fait | texte(ref, type, numéro, date d'effet, rang, circulaire 0/1) |
| `article` | 2 | fait | article(ref, no) : article suivi dans la base |
| `version` | 7 | fait | version(id, ref, no, langue, valable_du, valable_jusqu'au (exclu), statut) |
| `nombres` | 2 | fait | nombres(id_version, nombres entre parenthèses, ex. '10,12') |
| `introduit` | 2 | fait | introduit(id_version, texte qui a créé cette version) |
| `modifie` | 3 | fait | modifie(texte, ref cible, no) : le texte réécrit l'article |
| `complete` | 3 | fait | complete(texte, ref cible, no) : ajout d'un alinéa ou d'un article |
| `abroge` | 3 | fait | abroge(texte, ref cible, no) |
| `repris_dans` | 4 | fait | repris_dans(ref, no, ref2, no2) : la règle abrogée se retrouve ailleurs |
| `date_ref` | 1 | paramètre | date à laquelle la question se place (aujourd'hui par défaut) |
| `candidat` | 2 | paramètre | candidat(ref, no) : article retrouvé par la recherche pour la question |
| `theme` | 3 | paramètre | theme(ref, no, concept) : thème d'un article candidat (lexique de l'ontologie) |
| `applicable` | 4 | dérivé | applicable(id_version, ref, no, langue) : version en vigueur à date_ref |
| `existe` | 2 | dérivé | existe(ref, no) : l'article existe déjà à date_ref |
| `abrogue` | 4 | dérivé | abrogue(ref, no, texte abrogeant, date d'effet) |
| `evolution_ulterieure` | 5 | dérivé | evolution_ulterieure(ref, no, date, texte, genre) : changement après date_ref |
| `pas_encore_en_vigueur` | 1 | dérivé | pas_encore_en_vigueur(ref) : le texte prend effet après date_ref |
| `valeur_indicative` | 1 | dérivé | valeur_indicative(ref) : circulaire = interprétation de l'administration |
| `lie` | 2 | dérivé | lie(texte, ref cible) : un texte modifie, complète ou abroge l'autre |
| `inexistant` | 3 | dérivé | inexistant(ref, no, date) : l'article n'existe pas encore à date_ref |
| `regle_actuelle` | 5 | dérivé | regle_actuelle(ref, no, ref2, no2) : où lire la règle d'un article abrogé |
| `divergence_fr_ar` | 4 | dérivé | divergence_fr_ar(ref, no, nombres FR, nombres AR) : éditions FR et AR en désaccord (à vérifier) |
| `regle_de_l_epoque` | 4 | dérivé | regle_de_l_epoque(ref, no, ref2, no2) : ref2/no2 n'est pas encore en vigueur ; la règle de l'époque se lit dans ref/no |
| `a_joindre` | 3 | dérivé | a_joindre(ref, no2, no) : article du même numéro de base (12 bis pour 12) |
| `consulter_texte` | 3 | dérivé | consulter_texte(texte, ref, no) : abrogé sans reprise connue -> lire le texte abrogeant |
| `confiance_reduite` | 3 | dérivé | confiance_reduite(ref, no, motif) : la réponse sur cet article doit être donnée avec une confiance réduite |
| `prevaut` | 5 | dérivé | prevaut(ref1, no1, ref2, no2, motif) : en cas de contradiction, 1 l'emporte sur 2 |

**fait** = donné par la base de données (semaine 3) · **paramètre** = change à chaque question (date, articles retrouvés) · **dérivé** = conclu par une règle.

## 3. Les règles

### R1 version en vigueur (strate 0)

```
SI   version(?V, ?R, ?N, ?L, ?De, ?A, ?_)
  ET date_ref(?D)
  ET ?De <= ?D
  ET ?D < ?A
ALORS applicable(?V, ?R, ?N, ?L)
```

_Principe_ : Une version est en vigueur à D si valid_from <= D < valid_to (docs/ontologie.md, règle 1).

_Phrase de trace_ : « au {D}, la version {V} de {R} art. {N} ({L}) est en vigueur (du {De} jusqu'au {A}) »

### R2 existence (strate 0)

```
SI   version(?_, ?R, ?N, ?_, ?De, ?_, ?_)
  ET date_ref(?D)
  ET ?De <= ?D
ALORS existe(?R, ?N)
```

_Principe_ : Un article n'existe pas avant l'entrée en vigueur de sa première version.

_Phrase de trace_ : « l'article {N} de {R} existe au {D} (première version le {De} ou avant) »

### R3 abrogation (strate 0)

```
SI   abroge(?T, ?R, ?N)
  ET version(?_, ?R, ?N, ?_, ?_, ?A, abrogee)
  ET date_ref(?D)
  ET ?A <= ?D
ALORS abrogue(?R, ?N, ?T, ?A)
```

_Principe_ : Un article abrogé n'est jamais présenté comme actuel (docs/ontologie.md, règle 3).

_Phrase de trace_ : « {R} art. {N} est abrogé depuis le {A} par {T} : il ne doit pas être présenté comme actuel »

### R4 modification ultérieure (strate 0)

```
SI   applicable(?_, ?R, ?N, fr)
  ET version(?V2, ?R, ?N, fr, ?De2, ?_, ?_)
  ET introduit(?V2, ?T)
  ET date_ref(?D)
  ET ?De2 > ?D
ALORS evolution_ulterieure(?R, ?N, ?De2, ?T, modification)
```

_Principe_ : Une réponse datée signale ce qui a changé depuis.

_Phrase de trace_ : « la version en vigueur au {D} de {R} art. {N} sera remplacée le {De2} par {T} »

### R5 abrogation ultérieure (strate 0)

```
SI   applicable(?_, ?R, ?N, fr)
  ET abroge(?T, ?R, ?N)
  ET version(?_, ?R, ?N, fr, ?_, ?A, abrogee)
  ET date_ref(?D)
  ET ?A > ?D
ALORS evolution_ulterieure(?R, ?N, ?A, ?T, abrogation)
```

_Phrase de trace_ : « {R} art. {N}, en vigueur au {D}, sera abrogé le {A} par {T} »

### R6 texte pas encore en vigueur (strate 0)

```
SI   texte(?R, ?_, ?_, ?Dt, ?_, ?_)
  ET date_ref(?D)
  ET ?Dt > ?D
ALORS pas_encore_en_vigueur(?R)
```

_Principe_ : Un texte n'est applicable qu'à partir de sa date d'effet (publication, sauf disposition contraire).

_Phrase de trace_ : « {R} ne prend effet que le {Dt} : il n'existe pas encore au {D} »

### R7 circulaire (strate 0)

```
SI   texte(?R, ?_, ?_, ?_, ?_, 1)
ALORS valeur_indicative(?R)
```

_Principe_ : Rang 5 de la hiérarchie des normes.

_Phrase de trace_ : « {R} est une circulaire : interprétation de l'administration, qui ne s'impose pas au juge »

### R8 lien (modifie) (strate 0)

```
SI   modifie(?T, ?R, ?_)
ALORS lie(?T, ?R)
```

_Phrase de trace_ : « {T} modifie un article de {R} »

### R8 lien (complete) (strate 0)

```
SI   complete(?T, ?R, ?_)
ALORS lie(?T, ?R)
```

_Phrase de trace_ : « {T} complete un article de {R} »

### R8 lien (abroge) (strate 0)

```
SI   abroge(?T, ?R, ?_)
ALORS lie(?T, ?R)
```

_Phrase de trace_ : « {T} abroge un article de {R} »

### R9 article pas encore créé (strate 1)

```
SI   article(?R, ?N)
  ET date_ref(?D)
  ET NON existe(?R, ?N)
ALORS inexistant(?R, ?N, ?D)
```

_Principe_ : Un article créé par un texte modificatif (12 bis, 87 bis…) n'existe pas avant ce texte.

_Phrase de trace_ : « {R} art. {N} n'existait pas au {D} »

### R10 règle actuelle d'un article abrogé (strate 1)

```
SI   abrogue(?R, ?N, ?_, ?_)
  ET repris_dans(?R, ?N, ?R2, ?N2)
ALORS regle_actuelle(?R, ?N, ?R2, ?N2, renvoi)
```

_Principe_ : Renvois de data/amendements.yaml : l'article abrogé n'est pas supprimé, il est remplacé.

_Phrase de trace_ : « la règle de {R} art. {N} (abrogé) se lit maintenant dans {R2} art. {N2} »

### R11 divergence FR/AR (strate 1)

```
SI   applicable(?V1, ?R, ?N, fr)
  ET applicable(?V2, ?R, ?N, ar)
  ET nombres(?V1, ?S1)
  ET nombres(?V2, ?S2)
  ET incompatibles(?S1, ?S2)
ALORS divergence_fr_ar(?R, ?N, ?S1, ?S2)
```

_Principe_ : Afficher les deux et signaler (docs/ontologie.md, règle 6) ; l'arabe (édition originale) sert de référence d'AFFICHAGE, jamais de règle de décision cachée (docs/edition_reference.md, réponse de l'enseignant du 05/12/2026).

_Phrase de trace_ : « les éditions FR ({S1}) et AR ({S2}) de {R} art. {N} donnent des nombres différents : afficher les deux textes et l'écart, confiance réduite ; aucun texte réglant ce désaccord n'a été trouvé (absence de preuve) ; à vérifier sur le PDF »

### R12 article du même numéro de base (strate 1)

```
SI   candidat(?R, ?N)
  ET article(?R, ?N2)
  ET applicable(?_, ?R, ?N2, ?_)
  ET meme_famille(?N, ?N2)
ALORS a_joindre(?R, ?N2, ?N)
```

_Principe_ : 12 bis, 73-1…73-6 complètent l'article 12 ou 73 : la question sur l'un touche aussi les autres.

_Phrase de trace_ : « {R} art. {N2} (même numéro de base que l'article {N}) est joint au dossier »

### R16 règle de l'époque (strate 1)

```
SI   candidat(?R2, ?N2)
  ET pas_encore_en_vigueur(?R2)
  ET repris_dans(?R, ?N, ?R2, ?N2)
  ET date_ref(?D)
ALORS regle_de_l_epoque(?R, ?N, ?R2, ?N2)
```

_Principe_ : Inverse de R10 : la recherche renvoie le texte récent, mais la question porte sur une date où l'ancien article s'appliquait.

_Phrase de trace_ : « {R2} art. {N2} n'est pas encore en vigueur au {D} : la règle de l'époque se lit dans {R} art. {N} »

### R13 abrogé sans reprise connue (strate 2)

```
SI   abrogue(?R, ?N, ?T, ?_)
  ET NON regle_actuelle(?R, ?N, ?_, ?_, ?_)
ALORS consulter_texte(?T, ?R, ?N)
```

_Phrase de trace_ : « {R} art. {N} est abrogé par {T} et aucune reprise n'est référencée : lire {T} »

### R14 hiérarchie des normes (strate 2)

```
SI   candidat(?R1, ?N1)
  ET candidat(?R2, ?N2)
  ET theme(?R1, ?N1, ?C)
  ET theme(?R2, ?N2, ?C)
  ET texte(?R1, ?_, ?_, ?Dt1, ?G1, ?_)
  ET texte(?R2, ?_, ?_, ?Dt2, ?G2, ?_)
  ET ?G1 < ?G2
  ET NON pas_encore_en_vigueur(?R1)
  ET NON pas_encore_en_vigueur(?R2)
  ET NON abrogue(?R1, ?N1, ?_, ?_)
  ET NON abrogue(?R2, ?N2, ?_, ?_)
ALORS prevaut(?R1, ?N1, ?R2, ?N2, hiérarchie)
```

_Principe_ : Le rang le plus petit (norme supérieure) l'emporte : docs/ontologie.md, règle 5.

_Phrase de trace_ : « {R1} art. {N1} (rang {G1}) l'emporte sur {R2} art. {N2} (rang {G2}) en cas de contradiction sur « {C} » »

### R15 postériorité (strate 2)

```
SI   candidat(?R1, ?N1)
  ET candidat(?R2, ?N2)
  ET theme(?R1, ?N1, ?C)
  ET theme(?R2, ?N2, ?C)
  ET texte(?R1, ?_, ?_, ?Dt1, ?G1, ?_)
  ET texte(?R2, ?_, ?_, ?Dt2, ?G2, ?_)
  ET theme(?R1, ?N1, ?C2)
  ET theme(?R2, ?N2, ?C2)
  ET ?C != ?C2
  ET ?G1 == ?G2
  ET ?Dt1 > ?Dt2
  ET NON lie(?R1, ?R2)
  ET NON lie(?R2, ?R1)
  ET NON pas_encore_en_vigueur(?R1)
  ET NON pas_encore_en_vigueur(?R2)
  ET NON abrogue(?R1, ?N1, ?_, ?_)
  ET NON abrogue(?R2, ?N2, ?_, ?_)
ALORS prevaut(?R1, ?N1, ?R2, ?N2, postériorité)
```

_Principe_ : À rang égal, le texte le plus récent l'emporte ; seulement si les deux articles partagent au moins deux thèmes (un seul thème = trop de faux rapprochements : « salaire » apparaît partout) et pas entre un texte et son texte modificatif (versions).

_Phrase de trace_ : « à rang égal ({G1}), {R1} art. {N1} (du {Dt1}) l'emporte sur {R2} art. {N2} (du {Dt2}) en cas de contradiction sur « {C} » »

### R17 confiance réduite (strate 2)

```
SI   divergence_fr_ar(?R, ?N, ?_, ?_)
ALORS confiance_reduite(?R, ?N, divergence FR/AR)
```

_Principe_ : Semaine 5 : une divergence entre éditions n'est jamais résolue en silence ; elle baisse le niveau de confiance affiché (explain.py).

_Phrase de trace_ : « {R} art. {N} : confiance réduite (divergence FR/AR non tranchée par un texte) »

## 4. Exemple : article 22 de la loi 90-11 (durée légale du travail)

### Question posée au 2026-11-28

- passages retenus : ordonnance 97-03 art. 2 [regle_actuelle]
- écartés : loi 90-11 art. 22 — abrogé depuis le 1997-03-12 par ordonnance 97-03

Trace des règles :

1. R3 abrogation : loi 90-11 art. 22 est abrogé depuis le 1997-03-12 par ordonnance 97-03 : il ne doit pas être présenté comme actuel
1. R10 règle actuelle d'un article abrogé : la règle de loi 90-11 art. 22 (abrogé) se lit maintenant dans ordonnance 97-03 art. 2

Preuve détaillée de la première conclusion :

```
abrogue(loi:90-11, 22, ordonnance:97-03, 1997-03-12)
└─ R3 abrogation : loi:90-11 art. 22 est abrogé depuis le 1997-03-12 par ordonnance:97-03 : il ne doit pas être présenté comme actuel
   abroge(ordonnance:97-03, loi:90-11, 22)   [fait]
   version(875, loi:90-11, 22, ar, 1990-04-21, 1997-03-12, abrogee)   [fait]
   date_ref(2026-11-28)   [paramètre]
   · 1997-03-12 <= 2026-11-28
```

### Question posée au 1995-01-01

- passages retenus : loi 90-11 art. 22 [recherche]
- écartés : aucun

Trace des règles :

1. R5 abrogation ultérieure : loi 90-11 art. 22, en vigueur au 1995-01-01, sera abrogé le 1997-03-12 par ordonnance 97-03

Preuve détaillée de la première conclusion :

```
evolution_ulterieure(loi:90-11, 22, 1997-03-12, ordonnance:97-03, abrogation)
└─ R5 abrogation ultérieure : loi:90-11 art. 22, en vigueur au 1995-01-01, sera abrogé le 1997-03-12 par ordonnance:97-03
   applicable(719, loi:90-11, 22, fr)
   └─ R1 version en vigueur : au 1995-01-01, la version 719 de loi:90-11 art. 22 (fr) est en vigueur (du 1990-04-21 jusqu'au 1997-03-12)
      version(719, loi:90-11, 22, fr, 1990-04-21, 1997-03-12, abrogee)   [fait]
      date_ref(1995-01-01)   [paramètre]
      · 1990-04-21 <= 1995-01-01
      · 1995-01-01 < 1997-03-12
   abroge(ordonnance:97-03, loi:90-11, 22)   [fait]
   version(719, loi:90-11, 22, fr, 1990-04-21, 1997-03-12, abrogee)   [fait]
   date_ref(1995-01-01)   [paramètre]
   · 1997-03-12 > 1995-01-01
```

### « Et si… ? » : on remplace la date 2026-11-28 par 1995-01-01 et on recalcule

Conclusions qui disparaissent :

- `abrogue(loi:90-11, 22, ordonnance:97-03, 1997-03-12)`
- `abrogue(loi:90-11, 23, ordonnance:97-03, 1997-03-12)`
- `abrogue(loi:90-11, 24, ordonnance:97-03, 1997-03-12)`
- `abrogue(loi:90-11, 25, ordonnance:97-03, 1997-03-12)`
- `abrogue(loi:90-11, 26, ordonnance:97-03, 1997-03-12)`
- `regle_actuelle(loi:90-11, 22, ordonnance:97-03, 2, renvoi)`
- `regle_actuelle(loi:90-11, 23, ordonnance:97-03, 4, renvoi)`
- `regle_actuelle(loi:90-11, 24, ordonnance:97-03, 5, renvoi)`
- `regle_actuelle(loi:90-11, 25, ordonnance:97-03, 6, renvoi)`
- `regle_actuelle(loi:90-11, 26, ordonnance:97-03, 7, renvoi)`

Conclusions qui apparaissent :

- `applicable(719, loi:90-11, 22, fr)`
- `applicable(875, loi:90-11, 22, ar)`
