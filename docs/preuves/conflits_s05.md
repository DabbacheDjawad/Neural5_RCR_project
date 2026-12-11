# Audit de cohérence de la base (versions et conflits)

Résultat : **1 erreur(s)**, 10 alerte(s), 1 information(s).

| Mesure | Valeur |
|---|---|
| articles (texte, numéro) | 158 |
| versions d'articles | 315 |
| relations | 0 |

## Erreurs (à corriger)

| Contrôle | Où | Détail |
|---|---|---|
| base sans versions | data/jurideazor.sqlite | la table « relations » est vide : lancer scripts/build_versions.py (semaine 3) puis committer la base ; sans cela les règles R1 à R5 (version en vigueur à une date) ne s'appliquent pas |

## Alertes (à expliquer ou à relire sur le PDF)

| Contrôle | Où | Détail |
|---|---|---|
| divergence FR/AR | loi 90-11 art. 100 | nombres FR [30] ≠ AR [3] : à relire sur les deux PDF |
| divergence FR/AR | loi 90-11 art. 101 | nombres FR [3] ≠ AR [30] : à relire sur les deux PDF |
| divergence FR/AR | loi 90-11 art. 103 | nombres FR [15] ≠ AR [3] : à relire sur les deux PDF |
| divergence FR/AR | loi 90-11 art. 142 | nombres FR [2,3] ≠ AR [12,12] : à relire sur les deux PDF |
| divergence FR/AR | loi 90-11 art. 18 | nombres FR [10,12] ≠ AR [6,12] : à relire sur les deux PDF |
| opération non vérifiée | ordonnance:96-21 art. 4 → 13 | saisie manuelle après OCR abîmé : à contrôler sur le PDF |
| point à vérifier | data/amendements.yaml | ordonnance:96-21 art. 13 : « … est complété et rédigé comme suit : … La condition d'ancienneté prévue à l'alinéa 3 n'est pas requise … » (cible probable : art. 97) |
| point à vérifier | data/amendements.yaml | ordonnance:96-21 art. 16 : article absent de l'extraction |
| point à vérifier | data/amendements.yaml | ordonnance:96-21 art. 10 : cible 91 (l'OCR lit « Art. 9]. ») |
| point à vérifier | data/amendements.yaml | ordonnance:96-21 art. 15 : cible 100 (l'en-tête cité est mal lu) |

## Informations

| Contrôle | Où | Détail |
|---|---|---|
| édition manquante | loi 90-11 art. 146 | présent seulement en ar |
