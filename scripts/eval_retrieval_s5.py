"""Semaine 5 - Mesure de la recherche (BM25, E5, hybride) sur les 30 questions + diagnostic de l'arabe.

Répond à la correction de l'enseignant (retour de la semaine 4, priorité haute n° 1) :
  - un tableau PAR QUESTION (rang du bon article) pour BM25, E5 et hybride ;
  - les 12 questions de réglage séparées des 18 neuves ;
  - les 10 questions en arabe À PART, avec la CAUSE de l'absence de progrès du BM25 en arabe.

Variantes : V0 à V6 = celles de la semaine 4 (inchangées, donc comparables) ; V7 et V8 = les deux variantes de la semaine 5 :
  V7 BM25 + racines + abréviations + ARABE LÉGER (préfixes collés « لل، بال، وال... » retirés + lexique arabe)
  V8 hybride final + ARABE LÉGER  (E5 inchangé ; seule la partie BM25 de la fusion change)
Les variantes qui demandent E5 (V4, V5, V6, V8) ne sont mesurées que si sentence-transformers est installé : sinon « n/a » (rien n'est estimé).

Discipline de mesure : le lexique arabe a été construit en regardant le TEXTE DE LA LOI (docs/preuves/retrieval_s05.md, § 3), mais deux de ses
trois lignes ont été remarquées en examinant les échecs de QA03 et QA05, deux questions du jeu « dev ». Ce qui prouve quelque chose, ce sont
les questions du jeu « test » (jamais utilisées pour régler) : lisez la ligne « arabe · test » avant toute autre.

Usage
  python scripts/eval_retrieval_s5.py              # toutes les variantes (E5 si installé)
  python scripts/eval_retrieval_s5.py --no-dense   # variantes lexicales seulement (V0-V3, V7)
Sortie : docs/preuves/retrieval_s05.md, eval/retrieval_s5_details.csv
"""
import argparse
import csv
import os
import re

os.environ.setdefault("OMP_NUM_THREADS", "1")

from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.evalutil import first_rank, load_questions, retrieval_keys
from jurideazor.reasoning.retrieve import SYNONYMS_AR, Retriever, expand_query, tokenize

VARIANTS = [
    ("V0 avant : BM25 (semaine 2)", dict(mode="bm25", stem=0, expand=False, light=False)),
    ("V1 BM25 + racines", dict(mode="bm25", stem=5, expand=False, light=False)),
    ("V2 BM25 + abréviations", dict(mode="bm25", stem=0, expand=True, light=False)),
    ("V3 BM25 + racines + abréviations", dict(mode="bm25", stem=5, expand=True, light=False)),
    ("V4 E5 seul", dict(mode="dense", expand=False, light=False)),
    ("V5 hybride BM25 (S2) + E5", dict(mode="hybrid", stem=0, expand=False, light=False)),
    ("V6 hybride final : racines + abréviations + E5", dict(mode="hybrid", stem=5, expand=True, light=False)),
    ("V7 BM25 + racines + abréviations + arabe léger", dict(mode="bm25", stem=5, expand=True, light=True)),
    ("V8 hybride final + arabe léger", dict(mode="hybrid", stem=5, expand=True, light=True)),
]
DENSE = {"V4", "V5", "V6", "V8"}


def metrics(ranks):
    n = len(ranks)
    if not n:
        return None
    at = lambda k: sum(1 for r in ranks if r is not None and r <= k)
    return {"n": n, "r1": at(1), "r3": at(3), "r5": at(5), "mrr": sum(1 / r for r in ranks if r) / n}


def fmt(m):
    return "n/a" if not m else f"{m['r1']}/{m['n']} · {m['r3']}/{m['n']} · {m['r5']}/{m['n']} · {m['mrr']:.2f}"


def _rank(r: Retriever, q: dict, **kw):
    keys, loose = retrieval_keys(q)
    return first_rank(r.search(q["question"], k=10, **kw), keys, loose)


def _better(new, old) -> bool:
    """Vrai si `new` (rang ou None) est meilleur que `old`."""
    return new is not None and (old is None or new < old)


def diagnose(r: Retriever, q: dict, rk: dict) -> tuple[str, str, str, object]:
    """Diagnostic par ABLATION, pas par supposition : on rejoue la question (V3) -> arabe léger SANS lexique -> arabe léger AVEC lexique (V7).
    Retourne (mots de la question absents de l'article attendu, idem après arabe léger, cause mesurée, rang « léger sans lexique »)."""
    import jurideazor.reasoning.retrieve as rt
    keys, _ = retrieval_keys(q)
    texts = [r.get_passage(ref, no, "ar") for ref, no in keys if no]
    texts = [t[0] for t in texts if t]
    if not texts:
        return "?", "?", "article attendu introuvable dans l'index (à vérifier à la main)", None
    art_s = {w for t in texts for w in tokenize(t, 5, False)}
    art_l = {w for t in texts for w in tokenize(t, 5, True)}
    miss_s = [w for w in dict.fromkeys(tokenize(expand_query(q["question"], False), 5, False)) if w not in art_s]
    miss_l = [w for w in dict.fromkeys(tokenize(expand_query(q["question"], True), 5, True)) if w not in art_l]
    saved = list(rt.SYNONYMS_AR)
    rt.SYNONYMS_AR[:] = []
    try:
        no_lex = _rank(r, q, mode="bm25", stem=5, expand=True, light=True)
    finally:
        rt.SYNONYMS_AR[:] = saved
    a, c = rk.get("V3"), rk.get("V7")
    steps = []
    if _better(no_lex, a):
        steps.append("clitiques collés (لل، بال، وال…) : retirés par l'arabe léger")
    if _better(c, no_lex):
        steps.append("vocabulaire courant ≠ vocabulaire de la loi : comblé par le lexique arabe")
    if steps:
        cause = " ; puis ".join(steps)
        if c is None or c > 3:
            cause += f" (reste hors des 3 premiers : rang {c or '–'})"
    elif a is not None and a <= 3:
        cause = "aucune : l'article était déjà dans les 3 premiers"
    elif miss_l and len(miss_l) >= max(2, len(set(tokenize(q["question"], 5, True))) // 2):
        cause = "vocabulaire de la question ≠ vocabulaire de la loi : le lexique ne suffit pas, seule la recherche par le sens (E5) peut le combler"
    else:
        cause = "concurrence : tous les mots de la question sont dans l'article, mais d'autres passages ont un meilleur score BM25"
    return " ".join(miss_s[:8]) or "—", " ".join(miss_l[:8]) or "—", cause, no_lex


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dense", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    r = Retriever.from_cfg(cfg, use_dense=not args.no_dense)
    dense_ok = r.dense_error is None
    if not dense_ok:
        print(f"[recherche] {r.dense_error} : les variantes E5 sont marquées n/a")
    allq = load_questions(ROOT)
    qs = [q for q in allq if q["hors_perimetre"] != "oui"]
    ranks: dict[str, dict[str, int | None]] = {}
    for name, kw in VARIANTS:
        vid = name.split()[0]
        if vid in DENSE and not dense_ok:
            continue
        ranks[vid] = {}
        for q in qs:
            keys, loose = retrieval_keys(q)
            ranks[vid][q["id"]] = first_rank(r.search(q["question"], k=10, **kw), keys, loose)

    n_ar = sum(1 for q in allq if q["langue"] == "ar")
    subsets = [("12 « dev »", lambda q: q["jeu"] == "dev"), ("18 « test »", lambda q: q["jeu"] == "test"),
               ("français", lambda q: q["langue"] == "fr"), ("arabe · dev", lambda q: q["langue"] == "ar" and q["jeu"] == "dev"),
               ("arabe · test", lambda q: q["langue"] == "ar" and q["jeu"] == "test"), ("arabe · toutes", lambda q: q["langue"] == "ar"),
               ("toutes", lambda q: True)]
    out = ["# Recherche : BM25, E5 et hybride sur les 30 questions (semaine 5)", "",
           f"{len(qs)} questions évaluées sur {len(allq)} ; les {len(allq) - len(qs)} questions hors périmètre attendent un REFUS (garde-fous, `eval_s4.py --calibrate`), pas un article. "
           f"Parmi les {len(allq)} questions : {sum(1 for q in allq if q['jeu'] == 'dev')} de réglage (« dev »), {sum(1 for q in allq if q['jeu'] == 'test')} neuves (« test ») ; "
           f"{n_ar} en arabe.",
           "Rang du premier article attendu parmi les 10 premiers résultats (un article = une ligne, éditions FR et AR réunies).", ""]
    if not dense_ok:
        out += [f"> **Variantes E5 non mesurées** : modèle non chargé (`{r.dense_error}`). Relancer sur une machine avec `sentence-transformers` ; rien n'est estimé.", ""]
    out += ["## 1. Résultats par variante (rappel@1 · @3 · @5 · MRR)", "", "| Variante | " + " | ".join(s for s, _ in subsets) + " |", "|---|" + "---|" * len(subsets)]
    for name, _ in VARIANTS:
        vid = name.split()[0]
        out.append(f"| {name} | " + " | ".join(fmt(metrics([ranks[vid][q["id"]] for q in qs if f(q)])) if vid in ranks else "n/a" for _, f in subsets) + " |")

    out += ["", "## 2. Tableau par question : rang du bon article", "",
            "| id | jeu | lang | question | " + " | ".join(n.split()[0] for n, _ in VARIANTS) + " |", "|---|---|---|---|" + "---|" * len(VARIANTS)]
    rows = []
    for q in allq:
        if q["hors_perimetre"] == "oui":
            out.append(f"| {q['id']} | {q['jeu']} | {q['langue']} | {q['question'][:50]} | " + " | ".join("refus attendu" if i == 0 else "" for i in range(len(VARIANTS))) + " |")
            continue
        cells = []
        for name, _ in VARIANTS:
            vid = name.split()[0]
            cells.append("n/a" if vid not in ranks else ("–" if ranks[vid][q["id"]] is None else str(ranks[vid][q["id"]])))
        out.append(f"| {q['id']} | {q['jeu']} | {q['langue']} | {q['question'][:50]} | " + " | ".join(cells) + " |")
        rows.append({"id": q["id"], "jeu": q["jeu"], "langue": q["langue"], "question": q["question"], **{n.split()[0]: c for (n, _), c in zip(VARIANTS, cells)}})
    out += ["", "Lecture : « 1 » = premier résultat ; « – » = absent des 10 premiers ; « n/a » = variante non mesurée.", ""]

    out += ["## 3. Les questions en arabe, à part : pourquoi le BM25 ne progressait pas", "",
            "Diagnostic par ABLATION : chaque question est rejouée avec l'arabe léger SANS puis AVEC le lexique, ce qui attribue le changement de rang à une cause précise. À confirmer à la lecture.", "",
            "| id | jeu | V3 (S4) | léger sans lexique | V7 (léger + lexique) | V4 (E5) | V8 | mots absents (actuel) | mots absents (léger) | cause mesurée par ablation |", "|---|---|---|---|---|---|---|---|---|---|"]
    get = lambda vid, q: ("n/a" if vid not in ranks else ("–" if ranks[vid][q["id"]] is None else str(ranks[vid][q["id"]])))
    for q in (q for q in qs if q["langue"] == "ar"):
        ms, ml, cause, nl = diagnose(r, q, {v: ranks[v][q["id"]] for v in ranks})
        out.append(f"| {q['id']} | {q['jeu']} | {get('V3', q)} | {'–' if nl is None else nl} | {get('V7', q)} | {get('V4', q)} | {get('V8', q)} | {ms} | {ml} | {cause} |")
    out += ["", "Lexique arabe de la semaine 5 (formes normalisées ; chaque ligne est vérifiable dans `data/articles/90-11.jsonl`) :", ""]
    out += [f"- `{p}` → `{a}`" for p, a in SYNONYMS_AR]
    out += ["", "Limite : l'arabe léger n'unifie pas deux dérivés d'une même racine (« تجربة » ≠ « تجريبية »). Seul le lexique (3 lignes) ou E5 le fait ; "
                "un analyseur morphologique complet (CAMeL Tools, Farasa) serait la suite logique, hors périmètre de cette semaine."]

    if rows:
        with open(ROOT / "eval/retrieval_s5_details.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/retrieval_s05.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
