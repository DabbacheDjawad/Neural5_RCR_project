# Semaine 5 : versions et conflits, sources citées, explicabilité, outils

Objectif de la semaine (planning du « Déroulement des projets ») : *mise à jour, sources, explicabilité, outils* : citer les sources, gérer versions et conflits,
afficher la trace, brancher au moins un outil réel. Cette semaine traite aussi les trois corrections demandées par l'enseignant après la semaine 4.

## 1. Ce qui est nouveau

| Brique | Fichiers | Ce que ça fait |
|---|---|---|
| Conflits et versions | `reasoning/conflicts.py`, `reasoning/numbers.py`, règle R17 (`rules.py`) | détecte deux articles qui donnent des valeurs différentes pour la même chose, les départage (hiérarchie des normes, puis postériorité) ou dit qu'ils ne le sont pas ; audit de cohérence de la base |
| Mise à jour du corpus | `maj.py`, `scripts/maj_corpus.py`, `scripts/audit_conflits.py` | liste les numéros du JO pas encore collectés, repère les textes qui ressemblent à une modification de la loi 90-11, contrôle la base après mise à jour |
| Sources citées | `reasoning/sources.py`, `web/` | une fiche par article : texte exact FR et AR, version, Journal officiel, lien PDF ; chaque citation est rapprochée de sa fiche ou signalée « non fondée » |
| Explicabilité | `reasoning/explain.py` | parcours en étapes, règles déclenchées avec leur preuve, niveau de confiance **motivé**, trajectoire |
| Outils | `reasoning/tools.py`, `eval/outils_test.csv`, `scripts/eval_outils.py` | six outils déterministes ; la valeur de la loi est **lue dans l'article en vigueur**, jamais écrite de mémoire |
| Interface | `web/app.py`, `scripts/serve.py` | page web : question → réponse + sources + raisonnement |
| Arabe | `retrieve.py` (arabe léger, lexique), `ocr_metrics.py`, `scripts/arabe_cloture.py`, `scripts/arabe_vers_base.py` | recherche arabe améliorée et diagnostiquée ; CER/WER corrects ; clôture contrôlée |

```
question ─► langue + date ─► recherche (BM25 + E5) ─► garde-fous G1-G4 ─► règles R1-R17 (versions, abrogations, divergences)
                                                                          │
                                       conflits entre articles ◄──────────┤  conflicts.py
                                       outils (plan | native)  ◄──────────┘  tools.py : le modèle DEMANDE, le programme EXÉCUTE
                                                         │
                                  modèle (gpt-oss-120b, passages + notes) ─► vérification ─► fiches sources ─► explication ─► interface
```

## 2. Versions et conflits

**Versions** (inchangé depuis la semaine 4, rappel) : pour une date donnée, c'est la version en vigueur à cette date qui compte (règles R1 à R6, R16).
Exemple : « durée légale du travail en 1995 » → art. 22 de la loi 90-11 (44 h), qui sera abrogé le 12 mars 1997 ; l'article 2 de l'ordonnance 97-03 (40 h) n'existe pas encore.

**Conflits** (nouveau). Un conflit n'est pas une version : c'est deux textes *en vigueur en même temps* qui disent des choses différentes. Deux sortes :

| Sorte | Quand | Résolution |
|---|---|---|
| `valeurs` | deux articles de textes différents, même thème (ontologie), **phrases comparables** (au moins 4 mots communs hors nombres et unités) et valeurs disjointes (44 h / 46 h) | 1. norme de rang supérieur ; 2. à rang égal, texte à la date d'effet la plus récente (déjà en vigueur) ; 3. sinon **non résolu** : on affiche les deux valeurs et la confiance baisse |
| `fr_ar` | les éditions FR et AR d'un article donnent des nombres différents (art. 18 : 10 mois / 6 mois) | **jamais résolu** : les deux textes sont affichés, avec l'écart ; « aucun texte réglant ce désaccord n'a été trouvé » (absence de preuve, pas un fait établi) ; confiance « moyenne » |

Exclusions volontaires : deux versions d'un même article, ou un texte et son modificatif (ce sont des *versions*) ; une circulaire (rang 5) ne l'emporte jamais.
Condition « phrases comparables » ajoutée après un faux positif réel pendant le développement : « 2,5 jours de congé par mois, plafond 30 jours » (art. 41) et
« 15 jours ouvrables » (art. 44 modifié) sont des nombres de jours sur le même thème qui **ne se contredisent pas** ; sans cette condition le système aurait dit au modèle d'écarter une valeur valable
(test de non-régression : `test_two_different_quantities_in_the_same_theme_are_not_a_conflict`).

**Limites assumées** : le principe *lex specialis* (la règle spéciale déroge à la règle générale) n'est pas implémenté ; la détection de valeurs ne couvre que les quantités chiffrées
(heures, jours, mois, ans, semaines, %), pas les contradictions de sens ; elle n'est fiable que si la table `relations` est à jour (sinon un texte et son modificatif ne sont pas reconnus comme tels).

**Audit de la base** (`python scripts/audit_conflits.py`) : intervalles vides ou qui se chevauchent, trous entre versions, statuts incohérents, relations vers un article inconnu,
abrogation sans version « abrogée », divergences FR/AR, opérations saisies à la main et non vérifiées. Code de sortie 1 s'il reste une *erreur* (à lancer avant toute évaluation).

### Mettre à jour le corpus

1. `python -m jurideazor download` puis `python -m jurideazor process` (nouveaux numéros du JO ; robots.txt respecté, fréquence limitée).
2. `python scripts/maj_corpus.py` → `docs/preuves/maj_s05.md` : numéros manquants, et textes qui ressemblent à un texte modifiant la loi 90-11 (S1 : titre ; S2 : corps du texte).
3. Un membre **lit** le texte sur le PDF ; s'il modifie vraiment la loi, il ajoute l'entrée dans `data/amendements.yaml` (avec la page) ; un autre la relit. *Un candidat n'est pas une modification établie.*
4. `python scripts/build_versions.py && python scripts/build_graph.py && python scripts/build_index.py`.
5. `python scripts/audit_conflits.py && python -m pytest`.

Le détecteur retrouve 3 des 5 textes modifiants déjà connus (91-29, 96-21, 97-03) ; il rate 94-03 et 97-02, **justement les deux que la segmentation perd** (`docs/preuves/filtre_independant.md`).

## 3. Sources citées

Chaque article envoyé au modèle devient une **fiche** : texte exact (les deux éditions côte à côte quand elles existent), état (en vigueur / abrogé / version non suivie),
dates de la version, texte d'origine, numéro du JO et plage de pages du PDF, lien (ouvre le PDF à la première page du texte). La réponse est reliée aux fiches :
`[loi 90-11 art. 22]` devient un lien ; une citation sans fiche est affichée en rouge et listée « non fondée ».
*Limite* : la base enregistre la plage de pages du **texte**, pas la page de chaque article.

## 4. Explicabilité et niveau de confiance

Parcours : question → recherche → garde-fous → règles → conflits → outils → modèle → vérification, chaque étape avec un statut (✓ ℹ ⚠ ■). Chaque règle déclenchée garde sa phrase et son **arbre de preuve**.

| Confiance | Quand |
|---|---|
| **faible** | une alerte de vérification de gravité « erreur » (citation inexistante, nombre inventé, article abrogé cité comme actuel) |
| **moyenne** | divergence FR/AR non tranchée ; conflit de valeurs non résolu ; alerte « avertissement » ; version non suivie ; source = circulaire |
| **élevée** | aucun des cas ci-dessus |
| **refus** | le système refuse de répondre (garde-fous ou modèle) |

Ce n'est pas une probabilité : c'est un indicateur d'attention, toujours accompagné de ses raisons. La **trajectoire** (suite des étapes et des outils) est ce que la semaine 6 évaluera.

## 5. Outils

| Outil | Valeur lue dans la loi | Calcul |
|---|---|---|
| `duree_legale(date)` | art. 22 de la 90-11, ou l'article qui le remplace (renvoi de `amendements.yaml`) | aucun : lecture datée |
| `heures_supplementaires_max(date)` | 20 % de l'art. 31 | % × durée légale **du jour** |
| `conge_annuel(mois, date)` | 2,5 j/mois et plafond de 30 j de l'art. 41 (écrits en toutes lettres) | min(2,5 × mois ; 30) |
| `periode_essai(date)` | art. 18, éditions FR **et** AR | aucun : donne les deux et la divergence |
| `anciennete(début, fin)` | — | arithmétique de calendrier |
| `version_en_vigueur(texte, article, date)` | base de versions | — |

Garde-fous : liste fermée, niveau 1 (lire / calculer : aucun effet sur le monde), arguments validés, 3 appels au plus, **refus plutôt que valeur devinée** (« 14 mois de travail » : l'outil refuse),
sources jointes au contexte donc citables. Deux déclenchements : `--tools plan` (détection d'intention, déterministe, rejouable) et `--tools native` (le modèle choisit l'outil par function calling,
+1 appel ; **non testé contre le service réel dans le dépôt** : tests avec faux modèle).

## 6. Les trois corrections de la semaine 4

| Priorité | Constat | Ce qui est fait | Ce qui reste à faire par l'équipe |
|---|---|---|---|
| 1 Recherche E5/hybride + évaluation complète | les variantes E5 existaient dans `retrieval_avant_apres.md` mais le rapport disait l'inverse | `scripts/eval_retrieval_s5.py` : tableau **par question** (30 questions, 12 réglage / 18 neuves, arabe à part) + **diagnostic par ablation** de l'arabe ; arabe léger + lexique (V7, V8) | lancer le script avec E5 ; lancer `eval_s4.py` (≈ 84 appels, deux jours de quota) |
| 2 Graphe relu sur le PDF | « 55 » et « 95 » : deux populations différentes (55 = relations fortes, 95 = feuille) | `scripts/graph_verif.py` : réconciliation, tableau par type (k/n), contrôles de traçabilité, liste « qui doit quoi » | relire les 95 lignes sur le PDF (vérificateur ≠ relecteur), corriger les relations fausses |
| 3 Arabe et filtre | OCR « CER 91 % » ; relecture des 13 articles non tracée | `ocr_metrics.py` : CER/WER **alignés par ligne** ; validation qui refuse `NOM_DU_BINOME` ; `scripts/arabe_cloture.py` | relecture des 13 articles sur le PDF par un second membre ; nommer l'annotateur du filtre |

**Pourquoi le CER de 91 % était faux** : `error_rates` comparait la page OCR entière à la transcription entière. Sur une page à deux colonnes, l'OCR lit les colonnes dans un autre ordre et contient du texte
que la transcription ne reprend pas : la distance globale explose. La mesure alignée cherche chaque ligne de la transcription dans la page OCR, quel que soit l'ordre. Les deux chiffres sont publiés
(`docs/preuves/ocr_erreur_ar.md`). Une seule page : c'est un ordre de grandeur, pas une garantie.

**Les 13 articles saisis à la main n'étaient pas dans la base** : l'export `90-11_ar_manuel.jsonl` alimentait l'index de recherche, mais `data/jurideazor.sqlite` gardait l'ancien texte OCR
(art. 16 tronqué ; art. 100 = le contenu d'un autre article). Les règles de versions, les fiches sources et l'audit lisaient donc ce texte-là, ce qui produisait une fausse « divergence FR/AR » sur l'article 100.
`scripts/arabe_vers_base.py` met la base à jour (idempotent) et `scripts/arabe_cloture.py` bloque tant que la base et le fichier manuel diffèrent. À lancer **après** la relecture par un second membre.

**Arabe, causes constatées** (diagnostic par ablation, BM25 seul ; E5 à mesurer) :
1. *clitiques collés* : « للمستخدم » = لـ + ال + مستخدم ; la racine de la semaine 4 retirait « ال » seulement (QA04, QA06) ;
2. *vocabulaire* : la question dit « فترة التجربة », la loi dit « مدة تجريبية » ; la question dit « تسريح », l'art. 73 dit « العزل » (QA03, QA05) ;
3. *concurrence* : tous les mots sont dans l'article mais d'autres passages ont un meilleur score BM25 (QA01).

**Discipline de mesure** : le lexique arabe (3 lignes, chacune vérifiable dans le texte de la loi) a été remarqué en examinant les échecs de QA03 et QA05, deux questions du jeu « dev ».
Seul le jeu « test » prouve quelque chose, et il ne compte que **4 questions arabes** : l'amélioration est **indicative**, pas démontrée. L'option est **désactivée par défaut** (`rag.arabic_light: false`) ;
elle ne doit être activée que si V8 ≥ V6 avec E5.

## 7. Reproduire

```
pip install -r requirements.txt
python -m pytest                                    # plus de 240 tests, aucun appel réseau
python scripts/serve.py --stub                      # interface sans modèle  (http://127.0.0.1:5000)
python scripts/ask.py "..." --tools plan --explain --trace
python scripts/eval_outils.py                       # 14 cas (nécessite la base de versions de la semaine 3)
python scripts/eval_retrieval_s5.py                 # BM25 / E5 / hybride (E5 : sentence-transformers)
python scripts/audit_conflits.py && python scripts/graph_verif.py && python scripts/arabe_cloture.py && python scripts/ocr_erreur.py
```

## 8. Limites connues

* La base committée n'a **pas** la table `relations` remplie (voir `scripts/audit_conflits.py`) : sans elle les règles de versions ne s'appliquent pas et 4 cas sur 14 du jeu de test des outils échouent.
* `--tools native` n'a pas été exercé contre le vrai service.
* Les conflits de valeurs ne détectent que des quantités chiffrées entre phrases comparables ; pas de *lex specialis*.
* Arabe : 4 questions « test » seulement ; le diagnostic est mesuré sur BM25, pas sur E5.
* Interface : une requête à la fois, 10 questions par minute (quota partagé du modèle) ; pas d'authentification (usage local).
