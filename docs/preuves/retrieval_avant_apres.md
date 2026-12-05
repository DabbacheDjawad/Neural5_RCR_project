# Recherche : mesure avant / après sur 30 questions

Questions comptées : 24 (les 6 questions hors périmètre ne sont pas évaluées ici : elles servent aux garde-fous, `eval_s4.py --calibrate`).
Le rang du premier article attendu est cherché parmi les 10 premiers résultats (un article = une ligne ; les éditions FR et AR sont réunies).

## 1. Résultats par variante (rappel@1 · @3 · @5 · MRR)

| Variante | 12 questions « dev » (ont servi à régler) | 18 questions « test » (jamais utilisées pour régler) | en français | en arabe | toutes |
|---|---|---|---|---|---|
| V0 avant : BM25 (semaine 2) | 2/11 · 4/11 · 5/11 · 0.31 | 5/13 · 6/13 · 11/13 · 0.50 | 6/15 · 6/15 · 11/15 · 0.47 | 1/9 · 4/9 · 5/9 · 0.32 | 7/24 · 10/24 · 16/24 · 0.42 |
| V1 BM25 + racines | 1/11 · 5/11 · 5/11 · 0.25 | 8/13 · 11/13 · 12/13 · 0.74 | 8/15 · 11/15 · 11/15 · 0.61 | 1/9 · 5/9 · 6/9 · 0.35 | 9/24 · 16/24 · 17/24 · 0.51 |
| V2 BM25 + abréviations | 2/11 · 5/11 · 7/11 · 0.38 | 5/13 · 6/13 · 11/13 · 0.50 | 6/15 · 7/15 · 13/15 · 0.52 | 1/9 · 4/9 · 5/9 · 0.32 | 7/24 · 11/24 · 18/24 · 0.45 |
| V3 BM25 + racines + abréviations | 2/11 · 7/11 · 8/11 · 0.41 | 8/13 · 11/13 · 12/13 · 0.74 | 9/15 · 13/15 · 14/15 · 0.73 | 1/9 · 5/9 · 6/9 · 0.35 | 10/24 · 18/24 · 20/24 · 0.59 |
| V4 E5 seul | 3/11 · 6/11 · 6/11 · 0.37 | 3/13 · 8/13 · 9/13 · 0.45 | 4/15 · 8/15 · 9/15 · 0.40 | 2/9 · 6/9 · 6/9 · 0.43 | 6/24 · 14/24 · 15/24 · 0.41 |
| V5 hybride BM25 (S2) + E5 | 3/11 · 5/11 · 7/11 · 0.39 | 5/13 · 9/13 · 11/13 · 0.56 | 5/15 · 8/15 · 10/15 · 0.46 | 3/9 · 6/9 · 8/9 · 0.53 | 8/24 · 14/24 · 18/24 · 0.49 |
| V6 hybride final : racines + abréviations + E5 | 3/11 · 5/11 · 7/11 · 0.42 | 7/13 · 10/13 · 11/13 · 0.67 | 7/15 · 8/15 · 10/15 · 0.56 | 3/9 · 7/9 · 8/9 · 0.55 | 10/24 · 15/24 · 18/24 · 0.55 |

## 2. Détail par question (rang du premier article attendu)

| id | jeu | lang | question | V0 | V1 | V2 | V3 | V4 | V5 | V6 |
|---|---|---|---|---|---|---|---|---|---|---|
| Q01 | dev | fr | Quel est le jour de repos hebdomadaire légal ? | 4 | 3 | 4 | 3 | 3 | 4 | 4 |
| Q02 | dev | fr | Un contrat de travail peut-il être conclu à l'oral ? | 1 | 3 | 1 | 3 | 1 | 1 | 1 |
| Q03 | dev | fr | Dans quels cas un CDD est-il autorisé ? | – | – | 2 | 1 | – | – | 8 |
| Q04 | dev | fr | Quelles sont les obligations de l'employeur en matière d'h | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q05 | dev | fr | Un salarié est licencié sans motif : quels recours et quel | – | – | – | 2 | – | – | 6 |
| Q06 | dev | fr | Que prévoyait la loi sur les cas de recours au CDD en 1993 | – | – | 4 | 4 | – | – | 9 |
| QA01 | dev | ar | ما هو يوم الراحة الأسبوعية القانوني؟ | 6 | 8 | 6 | 8 | 3 | 2 | 3 |
| QA02 | dev | ar | هل يمكن إبرام عقد العمل شفهيا؟ | 3 | 3 | 3 | 3 | 9 | 4 | 4 |
| QA03 | dev | ar | ما هي المدة القصوى لفترة التجربة؟ | 6 | 9 | 6 | 9 | 1 | 1 | 1 |
| QA04 | dev | ar | ما هي الحالات التي يجوز فيها إبرام عقد عمل محدد المدة؟ | 2 | 2 | 2 | 2 | 3 | 3 | 3 |
| QA05 | dev | ar | هل يحق للمستخدم تسريح عامل دون إشعار مسبق؟ | – | – | – | – | – | – | – |
| Q08 | test | fr | Quelle est la durée légale hebdomadaire du travail aujourd | 5 | 1 | 5 | 1 | 1 | 1 | 1 |
| Q09 | test | fr | Quelle était la durée légale hebdomadaire du travail en 19 | 5 | 1 | 5 | 1 | 2 | 2 | 1 |
| Q10 | test | fr | Quelle était la durée légale hebdomadaire du travail le 1e | 5 | 1 | 5 | 1 | 1 | 2 | 1 |
| Q11 | test | fr | Comment le salaire national minimum garanti est-il fixé se | 4 | 2 | 4 | 2 | 5 | 3 | 2 |
| Q12 | test | fr | Que prévoit l'article 87 bis de la loi 90-11 sur le salair | – | – | – | – | – | – | – |
| Q13 | test | fr | Quelle est la durée maximale de la période d'essai ? | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| Q14 | test | fr | Quelle sanction l'employeur encourt-il s'il recourt au CDD | 1 | 1 | 1 | 1 | – | 10 | – |
| Q15 | test | fr | Quels articles de la loi 90-11 l'ordonnance 97-03 a-t-elle | 1 | 1 | 1 | 1 | – | 5 | 4 |
| Q16 | test | fr | Un contrat de travail sans écrit est-il un CDD ou un CDI ? | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| QA06 | test | ar | ما هي المدة القانونية للعمل الأسبوعية سنة 1995؟ | 5 | 4 | 5 | 4 | 2 | 2 | 2 |
| QA07 | test | ar | ما هو الحد الأدنى لسن التوظيف؟ | – | 2 | – | 2 | 8 | 5 | 2 |
| QA08 | test | ar | كم يوما من العطلة السنوية المدفوعة الأجر يستحق العامل؟ | 1 | 3 | 1 | 3 | 2 | 1 | 1 |
| QA09 | test | ar | ما هي الساعات التي يعتبر العمل فيها عملا ليليا؟ | 2 | 1 | 2 | 1 | 1 | 1 | 1 |

Lecture : « 1 » = le bon article est le premier résultat ; « – » = absent des 10 premiers ; « n/a » = variante non mesurée.
