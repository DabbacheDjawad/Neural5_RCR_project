# Recherche : mesure avant / après sur 30 questions

Questions comptées : 24 (les 6 questions hors périmètre ne sont pas évaluées ici : elles servent aux garde-fous, `eval_s4.py --calibrate`).
Le rang du premier article attendu est cherché parmi les 10 premiers résultats (un article = une ligne ; les éditions FR et AR sont réunies).

> **Variantes E5 non mesurées** : le modèle d'embeddings n'était pas chargé (`dense désactivé (BM25 seul)`). Relancez ce script sur une machine où `sentence-transformers` est installé ; rien n'a été estimé à la place.

## 1. Résultats par variante (rappel@1 · @3 · @5 · MRR)

| Variante | 12 questions « dev » (ont servi à régler) | 18 questions « test » (jamais utilisées pour régler) | en français | en arabe | toutes |
|---|---|---|---|---|---|
| V0 avant : BM25 (semaine 2) | 4/11 · 4/11 · 5/11 · 0.40 | 4/13 · 6/13 · 11/13 · 0.45 | 6/15 · 6/15 · 11/15 · 0.47 | 2/9 · 4/9 · 5/9 · 0.35 | 8/24 · 10/24 · 16/24 · 0.43 |
| V1 BM25 + racines | 2/11 · 4/11 · 5/11 · 0.27 | 7/13 · 10/13 · 12/13 · 0.68 | 8/15 · 11/15 · 11/15 · 0.61 | 1/9 · 3/9 · 6/9 · 0.30 | 9/24 · 14/24 · 17/24 · 0.49 |
| V2 BM25 + abréviations | 4/11 · 5/11 · 7/11 · 0.47 | 4/13 · 6/13 · 11/13 · 0.45 | 6/15 · 7/15 · 13/15 · 0.52 | 2/9 · 4/9 · 5/9 · 0.35 | 8/24 · 11/24 · 18/24 · 0.46 |
| V3 BM25 + racines + abréviations | 3/11 · 6/11 · 8/11 · 0.43 | 7/13 · 10/13 · 12/13 · 0.68 | 9/15 · 13/15 · 14/15 · 0.73 | 1/9 · 3/9 · 6/9 · 0.30 | 10/24 · 16/24 · 20/24 · 0.57 |
| V4 E5 seul | n/a | n/a | n/a | n/a | n/a |
| V5 hybride BM25 (S2) + E5 | n/a | n/a | n/a | n/a | n/a |
| V6 hybride final : racines + abréviations + E5 | n/a | n/a | n/a | n/a | n/a |

## 2. Détail par question (rang du premier article attendu)

| id | jeu | lang | question | V0 | V1 | V2 | V3 | V4 | V5 | V6 |
|---|---|---|---|---|---|---|---|---|---|---|
| Q01 | dev | fr | Quel est le jour de repos hebdomadaire légal ? | 4 | 3 | 4 | 3 | n/a | n/a | n/a |
| Q02 | dev | fr | Un contrat de travail peut-il être conclu à l'oral ? | 1 | 3 | 1 | 3 | n/a | n/a | n/a |
| Q03 | dev | fr | Dans quels cas un CDD est-il autorisé ? | – | – | 2 | 1 | n/a | n/a | n/a |
| Q04 | dev | fr | Quelles sont les obligations de l'employeur en matière d'h | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| Q05 | dev | fr | Un salarié est licencié sans motif : quels recours et quel | – | – | – | 2 | n/a | n/a | n/a |
| Q06 | dev | fr | Que prévoyait la loi sur les cas de recours au CDD en 1993 | – | – | 4 | 4 | n/a | n/a | n/a |
| QA01 | dev | ar | ما هو يوم الراحة الأسبوعية القانوني؟ | 1 | 4 | 1 | 4 | n/a | n/a | n/a |
| QA02 | dev | ar | هل يمكن إبرام عقد العمل شفهيا؟ | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| QA03 | dev | ar | ما هي المدة القصوى لفترة التجربة؟ | 8 | 10 | 8 | 10 | n/a | n/a | n/a |
| QA04 | dev | ar | ما هي الحالات التي يجوز فيها إبرام عقد عمل محدد المدة؟ | – | – | – | – | n/a | n/a | n/a |
| QA05 | dev | ar | هل يحق للمستخدم تسريح عامل دون إشعار مسبق؟ | – | – | – | – | n/a | n/a | n/a |
| Q08 | test | fr | Quelle est la durée légale hebdomadaire du travail aujourd | 5 | 1 | 5 | 1 | n/a | n/a | n/a |
| Q09 | test | fr | Quelle était la durée légale hebdomadaire du travail en 19 | 5 | 1 | 5 | 1 | n/a | n/a | n/a |
| Q10 | test | fr | Quelle était la durée légale hebdomadaire du travail le 1e | 5 | 1 | 5 | 1 | n/a | n/a | n/a |
| Q11 | test | fr | Comment le salaire national minimum garanti est-il fixé se | 4 | 2 | 4 | 2 | n/a | n/a | n/a |
| Q12 | test | fr | Que prévoit l'article 87 bis de la loi 90-11 sur le salair | – | – | – | – | n/a | n/a | n/a |
| Q13 | test | fr | Quelle est la durée maximale de la période d'essai ? | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| Q14 | test | fr | Quelle sanction l'employeur encourt-il s'il recourt au CDD | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| Q15 | test | fr | Quels articles de la loi 90-11 l'ordonnance 97-03 a-t-elle | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| Q16 | test | fr | Un contrat de travail sans écrit est-il un CDD ou un CDI ? | 1 | 1 | 1 | 1 | n/a | n/a | n/a |
| QA06 | test | ar | ما هي المدة القانونية للعمل الأسبوعية سنة 1995؟ | 5 | 4 | 5 | 4 | n/a | n/a | n/a |
| QA07 | test | ar | ما هو الحد الأدنى لسن التوظيف؟ | – | 3 | – | 3 | n/a | n/a | n/a |
| QA08 | test | ar | كم يوما من العطلة السنوية المدفوعة الأجر يستحق العامل؟ | 3 | 4 | 3 | 4 | n/a | n/a | n/a |
| QA09 | test | ar | ما هي الساعات التي يعتبر العمل فيها عملا ليليا؟ | 2 | 2 | 2 | 2 | n/a | n/a | n/a |

Lecture : « 1 » = le bon article est le premier résultat ; « – » = absent des 10 premiers ; « n/a » = variante non mesurée.
