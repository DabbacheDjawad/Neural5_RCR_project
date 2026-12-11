# Relecture du graphe sur le PDF (semaine 5)

## 1. Réconciliation « 55 » et « 95 »

| Ensemble | Lignes de la feuille | Pourquoi |
|---|---|---|
| Relations fortes (modifie, complete, abroge, repris_dans) | **55** | population à relire **en entier** : c'est le « 55 » du rapport de la semaine 4 |
| Échantillons (20 vise + 20 traite_de) | **40** | tirage au sort (graine fixe) : sert à estimer une précision, pas à tout relire |
| **Feuille** | **95** | = 55 + 40 : le « 95 » du rapport |

## 2. Avancement par type de relation

k/n = relations vérifiées sur le PDF / relations de la feuille. « Corrigées » = relations fausses dont la correction dans la base est notée.

| Type | Lignes (n) | Vérifiées | Erreurs trouvées | Corrigées | Non vérifiées | Relues par un 2e membre | k/n vérifiées |
|---|---|---|---|---|---|---|---|
| modifie | 11 | 10 | 0 | 0 | 1 | 10 | **10/11** |
| complete | 34 | 17 | 0 | 0 | 17 | 17 | **17/34** |
| abroge | 5 | 5 | 0 | 0 | 0 | 5 | **5/5** |
| repris_dans | 5 | 5 | 0 | 0 | 0 | 5 | **5/5** |
| vise | 20 | 0 | 0 | 0 | 20 | 0 | **0/20** |
| traite_de | 20 | 0 | 0 | 0 | 20 | 0 | **0/20** |
| **Total** | **95** | **37** | **0** | **0** | **58** | **37** | **37/95** |

**Relations fortes : 37/55 contrôlées sur le PDF** (0 fausse(s) trouvée(s), 0 corrigée(s)), 37/55 relues par un second membre.

## 3. Précision estimée sur les échantillons

| Type | Contrôlées | Correctes | Précision | Intervalle de confiance à 95 % (Wilson) |
|---|---|---|---|---|
| vise | 0 | — | non mesurée | — |
| traite_de | 0 | — | non mesurée | — |

## 4. Qui doit encore quoi

| Membre | À vérifier | À relire |
|---|---|---|
| Amin | 12 | 0 |
| Djawad | 11 | 0 |
| Moncef | 13 | 0 |
| Oussama | 11 | 0 |
| Siradj | 11 | 0 |

Détail pour un membre : `python scripts/graph_verif.py --todo Prénom`.

## 5. Relations fausses trouvées

Aucune pour l'instant.

## 6. Contrôles de traçabilité

- aucun problème de traçabilité
