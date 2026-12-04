"""Semaine 4 - Mesure AVANT / APRÈS de la recherche, variante par variante, sur les MÊMES 30 questions.

Jeu de test : eval/questions_test.csv (12 questions « dev » de la semaine 1, qui ont servi à régler la recherche ;
18 questions « test » écrites ensuite et jamais utilisées pour la régler : ce sont elles qui comptent pour juger les variantes).
Variantes : BM25 de la semaine 2 -> + racines -> + abréviations (CDD, CDI, SNMG) -> E5 seul -> hybride BM25 + E5 (RRF) -> hybride final.
Mesures   : rang du premier article attendu (1-10, « – » = absent des 10 premiers), rappel@1/3/5, MRR ; hors questions « hors périmètre ».
Les variantes E5 demandent le modèle (sentence-transformers) : sans lui elles sont signalées « n/a » et NON inventées.

Usage
  python scripts/eval_retrieval_s4.py                # toutes les variantes (E5 si installé)
  python scripts/eval_retrieval_s4.py --no-dense     # variantes lexicales seulement
Sortie : eval/retrieval_s4_details.csv, docs/preuves/retrieval_avant_apres.md
"""
import argparse
import csv
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")

from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.evalutil import first_rank, load_questions, retrieval_keys
from jurideazor.reasoning.retrieve import Retriever

VARIANTS = [
    ("V0 avant : BM25 (semaine 2)", dict(mode="bm25", stem=0, expand=False)),
    ("V1 BM25 + racines", dict(mode="bm25", stem=5, expand=False)),
    ("V2 BM25 + abréviations", dict(mode="bm25", stem=0, expand=True)),
    ("V3 BM25 + racines + abréviations", dict(mode="bm25", stem=5, expand=True)),
    ("V4 E5 seul", dict(mode="dense", expand=False)),
    ("V5 hybride BM25 (S2) + E5", dict(mode="hybrid", stem=0, expand=False)),
    ("V6 hybride final : racines + abréviations + E5", dict(mode="hybrid", stem=5, expand=True)),
]
DENSE = {"V4", "V5", "V6"}


def metrics(ranks: list[int | None]) -> dict:
    n = len(ranks)
    if not n:
        return {"n": 0}
    at = lambda k: sum(1 for r in ranks if r is not None and r <= k)
    return {"n": n, "r1": at(1), "r3": at(3), "r5": at(5), "mrr": sum(1 / r for r in ranks if r) / n}


def fmt(m: dict) -> str:
    return "n/a" if not m or m.get("n") == 0 else f"{m['r1']}/{m['n']} · {m['r3']}/{m['n']} · {m['r5']}/{m['n']} · {m['mrr']:.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dense", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    r = Retriever.from_cfg(cfg, use_dense=not args.no_dense)
    dense_ok = r.dense_error is None
    if not dense_ok:
        print(f"[recherche] {r.dense_error} : les variantes E5 sont marquées n/a")
    qs = [q for q in load_questions(ROOT) if q["hors_perimetre"] != "oui"]
    ranks: dict[str, dict[str, int | None]] = {}
    for name, kw in VARIANTS:
        vid = name.split()[0]
        if vid in DENSE and not dense_ok:
            continue
        ranks[vid] = {}
        for q in qs:
            keys, loose = retrieval_keys(q)
            ranks[vid][q["id"]] = first_rank(r.search(q["question"], k=10, **kw), keys, loose)

    subsets = [("12 questions « dev » (ont servi à régler)", lambda q: q["jeu"] == "dev"),
               ("18 questions « test » (jamais utilisées pour régler)", lambda q: q["jeu"] == "test"),
               ("en français", lambda q: q["langue"] == "fr"), ("en arabe", lambda q: q["langue"] == "ar"),
               ("toutes", lambda q: True)]
    out = ["# Recherche : mesure avant / après sur 30 questions", "",
           f"Questions comptées : {len(qs)} (les {sum(1 for q in load_questions(ROOT)) - len(qs)} questions hors périmètre ne sont pas évaluées ici : elles servent aux garde-fous, `eval_s4.py --calibrate`).",
           "Le rang du premier article attendu est cherché parmi les 10 premiers résultats (un article = une ligne ; les éditions FR et AR sont réunies).", ""]
    if not dense_ok:
        out += ["> **Variantes E5 non mesurées** : le modèle d'embeddings n'était pas chargé (`" + str(r.dense_error) + "`). "
                "Relancez ce script sur une machine où `sentence-transformers` est installé ; rien n'a été estimé à la place.", ""]
    out += ["## 1. Résultats par variante (rappel@1 · @3 · @5 · MRR)", "", "| Variante | " + " | ".join(s for s, _ in subsets) + " |", "|---|" + "---|" * len(subsets)]
    for name, _ in VARIANTS:
        vid = name.split()[0]
        if vid not in ranks:
            out.append(f"| {name} | " + " | ".join("n/a" for _ in subsets) + " |")
            continue
        out.append(f"| {name} | " + " | ".join(fmt(metrics([ranks[vid][q["id"]] for q in qs if f(q)])) for _, f in subsets) + " |")
    out += ["", "## 2. Détail par question (rang du premier article attendu)", "",
            "| id | jeu | lang | question | " + " | ".join(n.split()[0] for n, _ in VARIANTS) + " |", "|---|---|---|---|" + "---|" * len(VARIANTS)]
    rows = []
    for q in qs:
        cells = []
        for name, _ in VARIANTS:
            vid = name.split()[0]
            v = ranks.get(vid, {}).get(q["id"], "n/a") if vid in ranks else "n/a"
            cells.append("–" if v is None else str(v))
        out.append(f"| {q['id']} | {q['jeu']} | {q['langue']} | {q['question'][:58]} | " + " | ".join(cells) + " |")
        rows.append({"id": q["id"], "jeu": q["jeu"], "langue": q["langue"], "question": q["question"],
                     **{n.split()[0]: c for (n, _), c in zip(VARIANTS, cells)}})
    out += ["", "Lecture : « 1 » = le bon article est le premier résultat ; « – » = absent des 10 premiers ; « n/a » = variante non mesurée.", ""]
    with open(ROOT / "eval/retrieval_s4_details.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/retrieval_avant_apres.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
