# Complétude de la segmentation et du filtre sur le sommaire des JO

_Généré par `python scripts/filtre_independant.py completude` : le sommaire de chaque JO (édition française) sert de référence indépendante._

| JO | Textes numérotés au sommaire | Retrouvés par la segmentation | Perdus | Perdus jugés pertinents (titre)¹ |
|---|---|---|---|---|
| F1990006.txt | 8 | 5 | 3 | 0 |
| F1990017.txt | 1 | 1 | 0 | 0 |
| F1991068.txt | 19 | 17 | 2 | 0 |
| F1994020.txt | 6 | 5 | 1 | 1 |
| F1996043.txt | 8 | 7 | 1 | 0 |
| F1997003.txt | 7 | 5 | 2 | 2 |
| F2025001.txt | 10 | 10 | 0 | 0 |
| F2025002.txt | 24 | 24 | 0 | 0 |
| F2025003.txt | 3 | 2 | 1 | 0 |
| F2025004.txt | 1 | 1 | 0 | 0 |
| F2025005.txt | 1 | 1 | 0 | 0 |
| **Total** | **88** | **78** (89 %) | **10** | **3** |

¹ le titre du sommaire passé dans le même filtre (`keep` ou `review`).

## Textes du sommaire perdus par la segmentation

| JO | Texte | Jugement du filtre sur le titre | Titre |
|---|---|---|---|
| F1990006.txt | decret_executif 90-50 | reject | Décret exécutif n° 90-50 du 6 février 1990 fixant les conditions: et modalités d'établissement de l'acte admin |
| F1990006.txt | decret 82-217 | reject | décret n° 82-217 du 3 juillet 1982 relative aux indemnités compensatrices de frais engagés à NE 7 TOR de missi |
| F1990006.txt | decret_executif 90-10 | reject | Décret exécutif n° 90-10 du 1* janvier 1990 accordant un permis de recherche d'hydrocarbures, dit permis de Ze |
| F1991068.txt | decret_presidentiel 91-510 | reject | Décret présidentiel n° 91-510 du 22 décembre 1991 portant transfert de crédits au budget de fonctionnement de  |
| F1991068.txt | decret_executif 91-434 | reject | Décret exécutif n° 91-434 du 9 novembre 1991 portant réglementation des marchés publics (rectificatif), p- 218 |
| F1994020.txt | decret_legislatif 94-03 | keep | Décret législatif n° 94-03 du 30 Chaoual 1414 correspondant au 11 avril 1994 complétant la loi n° 90-11 du 21  |
| F1996043.txt | ordonnance 95-27 | reject | Ordonnance n° 95-27 du 8 Chaâbane 1416 correspondant au 30 décembre 1995 portant loi de finances pour 1996 (re |
| F1997003.txt | ordonnance 97-01 | keep | Ordonnance n° 97-01 du 2 Ramadhan 1417 correspondant au 11 janvier 1997 instituant l'indemnité de chômage-inte |
| F1997003.txt | ordonnance 97-02 | keep | Ordonnance n° 97-02 du 2 Ramadhan 1417 correspondant au 11 janvier 1997 complétant la loi n° 90-11 du 21 Avril |
| F2025003.txt | décision 25-01 | reject | Décision n° 25-01 du 2 Rajab 1446 correspondant au 2 janvier 2025 portant publication de la liste des banques  |

Attention : le sommaire contient aussi des rectificatifs et des rappels (ex. « décret n° 82-217 », « (rectificatif) ») qui ne sont pas de vrais textes manqués : **relire chaque ligne perdue** dans le PDF avant de la compter.

Lecture : un texte pertinent perdu ici est perdu **avant** le filtre : améliorer le filtre ne le retrouve pas, il faut corriger `segment.py`.
Les 148 entrées sans numéro (nominations, mises à la retraite…) ne sont pas comptées.
