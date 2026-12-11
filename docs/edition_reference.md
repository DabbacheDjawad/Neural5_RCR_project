# Quelle édition fait foi en cas de divergence FR / AR ? (cas de l'article 18)

**Règle d'AFFICHAGE (réponse de l'enseignant du 05/12/2026 : « cette lecture convient comme règle d'affichage, à condition de ne pas en faire une règle de décision cachée »).**
Pour la loi 90-11 (JO n° 17 du 25 avril 1990), l'**édition arabe est l'édition originale** ; l'édition française est une **traduction**. L'édition arabe sert donc de
**référence d'affichage** (elle est montrée en premier, avec la mention « édition originale »). **Ce n'est pas une règle de décision** : quand les deux éditions diffèrent,
le système ne tranche pas.

Ce que le système fait quand les deux éditions diffèrent (exemple : article 18, période d'essai) :
1. il **affiche les deux textes** et les deux valeurs, chacune attribuée à son édition (FR : dix (10) mois ; AR : six (06) mois) ;
2. il **affiche l'écart** et le niveau de confiance **réduit** (« moyenne ») avec son motif ;
3. il écrit **« aucun texte réglant ce désaccord n'a été trouvé dans le corpus »**, ce qui est une **absence de preuve** et non un fait établi ;
4. il renvoie au Journal officiel et ne choisit **jamais une édition en silence**.

## Sources qui justifient la règle d'affichage

| # | Source | Ce qu'elle établit |
|---|---|---|
| 1 | **Notre propre PDF français** — `data/text/fr/1990/F1990017.txt`, lignes 17-20 et 26 : tarifs « Édition originale » / « Édition originale **et sa traduction** » ; en-tête « **(TRADUCTION FRANÇAISE)** » | le JO français se présente lui-même comme la traduction d'une édition originale |
| 2 | **Décret n° 64-147 du 28 mai 1964 relatif à l'exécution des lois et règlements, art. 2** : « Le Journal officiel est rédigé en langue arabe. À titre provisoire, il comporte également une édition en langue française. » | l'édition arabe est l'édition du Journal officiel ; la française est « provisoire » |
| 3 | **Constitution de 1989, art. 3** (en vigueur en avril 1990) : « L'arabe est la langue nationale et officielle. » (même article 3 en 1996 et en 2016) | l'arabe est la langue officielle de l'État |
| 4 | **Loi n° 91-05 du 16 janvier 1991, art. 13** : le Journal officiel « est édité exclusivement en langue arabe » | confirmation postérieure (la loi 90-11 est d'avril 1990 : à titre de contexte, pas de base) |

Les sources 2 à 4 sont citées d'après le site de l'Université Laval (CEFAN, « Algérie : lois diverses à portée linguistique » et « La politique d'arabisation »,
`axl.cefan.ulaval.ca/afrique/algerie_loi-diverses.htm` et `.../algerie-3Politique_ling.htm`), qui reproduit ces textes : **c'est une source secondaire**.
**À faire (demandé par l'enseignant)** : citer les trois appuis avec la référence exacte, **vérifiée sur les textes eux-mêmes** (source officielle : JORADP, site du Secrétariat général du Gouvernement), pas d'après la source secondaire :

| Appui | Référence exacte à vérifier | Vérifié sur le texte officiel (lien, date, par qui) |
|---|---|---|
| Mention « traduction française » du JO français | `F1990017.pdf`, page ___ (en-tête) | ☐ |
| Décret n° 64-147 du 28 mai 1964, art. 2 | JORADP n° ___ du ___, page ___ | ☐ |
| Constitution (version en vigueur en avril 1990), art. 3 | texte du ___, article 3 | ☐ |

Le contrôle de l'article 18 en arabe (lecture du « (06) » sur l'image du PDF, et appartenance de l'article aux articles contrôlés) est tracé par `python scripts/arabe_cloture.py`.

## Réserve à écrire telle quelle dans le rapport

La même source universitaire note qu'en pratique les textes continuent d'être **traduits** en français (« version non officielle ») et que **même des juristes se réfèrent aux versions françaises**.
La référence est donc **arabe en droit**, mais l'usage est mixte : c'est pourquoi le système affiche toujours les deux valeurs. Nous n'avons trouvé **aucune disposition expresse** réglant le cas d'une divergence
entre les deux éditions : la décision ci-dessus repose sur les sources 1 à 3 (une édition originale arabe, une traduction), pas sur un texte qui trancherait ce cas précis.
Question posée à l'enseignant en semaine 4 : il a répondu que la lecture convient **comme règle d'affichage** (voir en tête de ce document).

## Ce que fait le code

* Règle **R11** (`reasoning/rules.py`) : les nombres écrits « en toutes lettres puis entre parenthèses » des deux éditions sont comparés ; un écart déclenche la divergence.
  Règle **R17** : la divergence entraîne une **confiance réduite** (`confiance_reduite`).
* La note donnée au modèle (`reasoning/legal.py`) demande de donner **les deux valeurs**, de signaler l'écart et la confiance réduite, de dire qu'aucun texte ne tranche, et **joint le texte de l'autre édition**.
  La consigne v2, règle 5 (`reasoning/prompts.py`), interdit de choisir une édition en silence. La constante `EDITION_REFERENCE = "ar"` ne sert qu'à l'ordre d'affichage.
* L'explication (`reasoning/explain.py`) fait passer la confiance à « moyenne » avec le motif ; l'interface (`web/app.py`) montre les deux éditions côte à côte dans la fiche source.
* Tests : `tests/test_week4_rules.py::test_divergence_note_reaches_the_dossier`, `tests/test_week5_explain.py::test_divergence_fr_ar_lowers_confidence_and_says_why`.
