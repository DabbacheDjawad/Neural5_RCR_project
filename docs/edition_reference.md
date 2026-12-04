# Quelle édition fait foi en cas de divergence FR / AR ? (cas de l'article 18)

**Décision de l'équipe (à signer) :** pour la loi 90-11 (JO n° 17 du 25 avril 1990), l'**édition arabe est la référence** ; l'édition française est une **traduction**.
Pour l'article 18, la durée maximale de la période d'essai est donc de **6 mois** (« ستة (06) أشهر »), portée à 12 mois pour les postes de haute qualification ;
l'édition française imprime « dix (10) mois » (divergence vérifiée sur les images des deux PDF : `docs/preuves/verification_pdf.md`).
Le système **affiche la valeur de l'édition arabe comme référence, signale l'écart avec la traduction française et renvoie au Journal officiel** : il ne choisit pas en silence.

## Sources qui justifient la décision

| # | Source | Ce qu'elle établit |
|---|---|---|
| 1 | **Notre propre PDF français** — `data/text/fr/1990/F1990017.txt`, lignes 17-20 et 26 : tarifs « Édition originale » / « Édition originale **et sa traduction** » ; en-tête « **(TRADUCTION FRANÇAISE)** » | le JO français se présente lui-même comme la traduction d'une édition originale |
| 2 | **Décret n° 64-147 du 28 mai 1964 relatif à l'exécution des lois et règlements, art. 2** : « Le Journal officiel est rédigé en langue arabe. À titre provisoire, il comporte également une édition en langue française. » | l'édition arabe est l'édition du Journal officiel ; la française est « provisoire » |
| 3 | **Constitution de 1989, art. 3** (en vigueur en avril 1990) : « L'arabe est la langue nationale et officielle. » (même article 3 en 1996 et en 2016) | l'arabe est la langue officielle de l'État |
| 4 | **Loi n° 91-05 du 16 janvier 1991, art. 13** : le Journal officiel « est édité exclusivement en langue arabe » | confirmation postérieure (la loi 90-11 est d'avril 1990 : à titre de contexte, pas de base) |

Les sources 2 à 4 sont citées d'après le site de l'Université Laval (CEFAN, « Algérie : lois diverses à portée linguistique » et « La politique d'arabisation »,
`axl.cefan.ulaval.ca/afrique/algerie_loi-diverses.htm` et `.../algerie-3Politique_ling.htm`), qui reproduit ces textes : **c'est une source secondaire**.
**À faire avant de signer** : retrouver le texte du décret 64-147 et de la Constitution sur une source officielle (JORADP, site du Secrétariat général du Gouvernement) et noter la référence exacte.

## Réserve à écrire telle quelle dans le rapport

La même source universitaire note qu'en pratique les textes continuent d'être **traduits** en français (« version non officielle ») et que **même des juristes se réfèrent aux versions françaises**.
La référence est donc **arabe en droit**, mais l'usage est mixte : c'est pourquoi le système affiche toujours les deux valeurs. Nous n'avons trouvé **aucune disposition expresse** réglant le cas d'une divergence
entre les deux éditions : la décision ci-dessus repose sur les sources 1 à 3 (une édition originale arabe, une traduction), pas sur un texte qui trancherait ce cas précis.
Question laissée à l'enseignant : confirme-t-il cette lecture ?

## Ce que fait le code

* Règle **R11** (`reasoning/rules.py`) : les nombres écrits « en toutes lettres puis entre parenthèses » des deux éditions sont comparés ; un écart déclenche la note de divergence.
* La note donnée au modèle dit que **l'édition arabe est la référence** (constante `EDITION_REFERENCE = "ar"`, `reasoning/legal.py`) et la consigne v2 (règle 5) demande de donner la valeur arabe puis de signaler la valeur française.
