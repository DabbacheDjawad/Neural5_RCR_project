# Outils d'IA utilisés dans le projet (déclaration)

Règle du module (« Règles d'usage de l'IA et des clés ») : chaque rapport hebdomadaire déclare les outils d'IA utilisés et pour quoi faire ; l'équipe reste
responsable de ce qu'elle rend. Ce fichier est la **liste unique** à laquelle les rapports renvoient. **Chaque membre corrige les lignes qui le concernent** :
une déclaration fausse est pire qu'une déclaration incomplète.

## 1. Dans le système rendu (le modèle commun imposé)

| Outil | Modèle | Sert à | Données envoyées | Contrôle |
|---|---|---|---|---|
| Groq (API) | `openai/gpt-oss-120b` (modèle commun, un seul pour toute la promotion) | rédiger les réponses à partir des seuls passages fournis ; en mode `--tools native`, choisir l'outil (function calling) ; juge facultatif (`--judge`) | textes de loi publics et question de test, jamais de donnée personnelle ni de clé | citations vérifiées par `verify.py` et rapprochées des fiches sources ; réponses en cache (`data/llm_cache`) ; nombre d'appels reporté dans chaque rapport |
| `intfloat/multilingual-e5-small` (local) | embeddings | recherche par le sens FR/AR | aucune (tourne sur la machine) | mesuré contre BM25 (`docs/preuves/retrieval_s05.md`) |
| Tesseract (local) | OCR fra / ara | texte des PDF scannés du JO | aucune | CER/WER mesurés (`docs/preuves/ocr_erreur_ar.md`) ; 13 articles saisis à la main |

## 2. Pour développer (assistants de programmation et de rédaction)

| Outil | Version | Pour quoi faire | Semaines | Par qui | Ce que l'humain a vérifié |
|---|---|---|---|---|---|
| Claude (Anthropic) | Claude Sonnet 5.5 | scripts avancés et documentation de la semaine 4 (déclaré dans le rapport S4) ; semaine 5 : conception et première rédaction des modules `conflicts`, `numbers`, `explain`, `sources`, `tools`, de l'interface web, des scripts d'évaluation et de la documentation, **et du diagnostic des anomalies relevées dans le dépôt** | S4, S5 | ______ *(à compléter : qui a lancé, relu, exécuté, adapté)* | tests exécutés (`python -m pytest`) ; chaque membre a relu et compris les fichiers qu'il committe |
| ChatGPT (OpenAI) | ______ | ______ *(à compléter : utilisé en semaine 3 ? pour quoi ? sinon supprimer cette ligne)* | ______ | ______ | ______ |
| ______ | | | | | |

## 3. Ce que l'IA n'a pas fait (à confirmer par la personne concernée)

* **Les 13 articles arabes saisis à la main** (`data/saisie_manuelle_ar.yaml`) ont été recopiés **depuis l'image de la page du PDF** du Journal officiel. Aucun outil d'IA ne les a produits, complétés ni traduits depuis le français.
  ☐ confirmé par ______________ le ______________ *(si ce n'est pas exact, ne pas cocher : écrire ce qui s'est passé, et marquer les articles concernés « source_illisible » ou les ressaisir depuis l'image)*
* **La relecture du graphe sur le PDF** (`eval/verification_graphe.csv`) a été faite par des personnes, en regardant le PDF, pas par un modèle.
  ☐ confirmé par ______________
* **Les étiquettes (`gold`) de l'échantillon du filtre** ont été posées par des personnes. ☐ confirmé par ______________ (annotateur) et ______________ (relecteur)

## 4. Données et clés

Une clé Groq par personne, jamais dans Git ni dans un rapport ; seuls des textes publics sont envoyés ; en cas de panne ou de quota épuisé, l'enseignant est prévenu sans changer de modèle.
