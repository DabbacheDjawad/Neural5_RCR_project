# Graphe de connaissances : types, nombres, statut de vérification

_Généré par `python scripts/graph_tableau.py` à partir de `data/graph/graphe.json` (712 nœuds, 1431 relations) et de `eval/verification_graphe.csv`. Aucune ligne n'est marquée « vérifiée » sans qu'une personne l'ait fait dans la feuille._

## 1. Nœuds

| Type | Nombre | Origine | Vérification |
|---|---|---|---|
| Texte | 92 | segmentation automatique du Journal officiel + filtre de pertinence | complétude mesurée : `docs/preuves/filtre_completude.md` |
| Article | 212 | découpage « Art. N » du texte OCR | 7 articles de la loi 90-11 relus sur l'image du PDF (`docs/preuves/verification_pdf.md`) ; numérotation contrôlée : `docs/preuves/arabe_s04.md` |
| Version | 387 | version initiale (extraction) + versions créées par les textes modificatifs | dates de validité non relues sur PDF ; voir les relations ci-dessous |
| Concept | 21 | ontologie écrite à la main (`ontology.py`) | définition, pas une extraction |

## 2. Relations

| Relation | De → vers | Nombre | Origine | Vérifiées (PDF) | Erreurs | Non vérifiées |
|---|---|---|---|---|---|---|
| modifie | Texte → Article | 11 | automatique (expressions régulières sur le texte modificatif) | 0 / 11 (toutes) | 0 | 11 / 11 |
| complete | Texte → Article | 34 | automatique (expressions régulières sur le texte modificatif) | 0 / 34 (toutes) | 0 | 34 / 34 |
| abroge | Texte → Article | 5 | automatique (expressions régulières sur le texte modificatif) | 0 / 5 (toutes) | 0 | 5 / 5 |
| repris_dans | Article → Article | 5 | saisie manuelle (data/amendements.yaml), une seule personne | 0 / 5 (toutes) | 0 | 5 / 5 |
| vise | Texte → Texte | 161 | automatique (visas : « vu la loi n° … ») | 0 / 20 (échantillon de 20) | 0 | 20 / 20 |
| traite_de | Article → Concept | 343 | automatique (mots-clés de l'ontologie) | 0 / 20 (échantillon de 20) | 0 | 20 / 20 |
| contient | Texte → Article | 212 | segmentation automatique (un texte contient ses articles) | 0 | 0 | tout (non vérifié) |
| a_version | Article → Version | 387 | automatique (versions d'un article) | 0 | 0 | tout (non vérifié) |
| introduit | Texte → Version | 242 | automatique (texte modificatif -> version qu'il crée) | 0 | 0 | tout (non vérifié) |
| remplacee_par | Version → Version | 31 | automatique (version -> version suivante) | 0 | 0 | tout (non vérifié) |

## 3. Précision estimée (échantillons relus)

* `vise` : échantillon de 20 tiré, pas encore relu
* `traite_de` : échantillon de 20 tiré, pas encore relu

## 4. Comment faire avancer ce tableau

1. `python scripts/graph_tableau.py --init` (une seule fois) crée `eval/verification_graphe.csv` : chaque relation est attribuée à un membre (`attribue_a`) et relue par un autre (`relecture_par`).
2. Le membre ouvre le PDF (`url_pdf`), lit le texte modificatif, note la page (`page_pdf`), met `statut = verifie` ou `erreur` et signe (`verifie_par`) ; l'autre membre confirme dans `relu_par`.
3. `python scripts/graph_tableau.py` régénère ce fichier ; commitez le CSV et ce fichier.
