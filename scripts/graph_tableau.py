"""Semaine 4 - Tableau du graphe (type, nombre, statut de vérification) + feuille de vérification des relations.

Lit data/graph/graphe.json (produit par scripts/build_graph.py, semaine 3) et eval/verification_graphe.csv (rempli à la main).
  python scripts/graph_tableau.py --init    # crée / complète la feuille eval/verification_graphe.csv (garde ce qui est déjà rempli)
  python scripts/graph_tableau.py           # écrit docs/preuves/graphe_s04.md

Statuts de vérification (colonne « statut » de la feuille, à remplir par un membre PUIS relu par un autre) :
  verifie  la relation est confirmée sur l'IMAGE du PDF officiel (page notée dans page_pdf)      erreur  la relation est fausse (dire pourquoi)
  (vide)   non vérifié
Les relations « modifie / complete / abroge / repris_dans » sont toutes dans la feuille (55) ; pour « vise » et « traite_de »
(trop nombreuses pour tout relire) la feuille contient un échantillon tiré au sort (graine fixe) : on en déduit une précision estimée.
Rien n'est marqué « vérifié » par le script : seules les personnes qui ont regardé le PDF le font.
"""
import argparse
import csv
import random
import sqlite3
from collections import Counter, defaultdict

from jurideazor.config import ROOT, load_config

SHEET = ROOT / "eval" / "verification_graphe.csv"
COLS = ["relation_id", "type", "source", "cible", "effet", "extrait_version", "url_pdf", "attribue_a", "relecture_par",
        "page_pdf", "verifie_par", "relu_par", "statut", "remarque"]
MEMBERS = ["Djawad", "Oussama", "Amin", "Siradj", "Moncef"]
FULL = ("modifie", "complete", "abroge", "repris_dans")
SAMPLED = {"vise": 20, "traite_de": 20}
ORIGIN = {
    "contient": "segmentation automatique (un texte contient ses articles)",
    "a_version": "automatique (versions d'un article)",
    "introduit": "automatique (texte modificatif -> version qu'il crée)",
    "remplacee_par": "automatique (version -> version suivante)",
    "vise": "automatique (visas : « vu la loi n° … »)",
    "traite_de": "automatique (mots-clés de l'ontologie)",
    "modifie": "automatique (expressions régulières sur le texte modificatif)",
    "complete": "automatique (expressions régulières sur le texte modificatif)",
    "abroge": "automatique (expressions régulières sur le texte modificatif)",
    "repris_dans": "saisie manuelle (data/amendements.yaml), une seule personne",
}


def load_graph():
    import json
    g = json.load(open(ROOT / "data/graph/graphe.json", encoding="utf-8"))
    return {n["id"]: n for n in g["nodes"]}, g["links"]


def pdf_urls():
    urls = {}
    try:
        cfg = load_config()
        conn = sqlite3.connect(cfg["paths"]["db"])
        for tid, url in conn.execute("SELECT id, source_url FROM texts"):
            urls[tid] = url
    except Exception:  # noqa: BLE001 : la base est facultative ici
        pass
    return urls


def relation_rows(nodes, links):
    urls = pdf_urls()
    a_version, introduit, vers = defaultdict(list), {}, {}
    for l in links:
        if l["rel"] == "a_version":
            a_version[l["source"]].append(l["target"])
        elif l["rel"] == "introduit":
            introduit[l["target"]] = l["source"]
    rows = []
    for l in links:
        rel, s, t = l["rel"], l["source"], l["target"]
        if rel not in FULL and rel not in SAMPLED:
            continue
        effet = extrait = ""
        if rel in ("modifie", "complete"):
            for v in a_version.get(t, []):
                if introduit.get(v) == s:
                    effet, extrait = nodes[v].get("valid_from", ""), nodes[v].get("extrait", "")
                    break
        elif rel == "abroge":
            for v in a_version.get(t, []):
                if nodes[v].get("status") == "abrogee":
                    effet, extrait = nodes[v].get("valid_to", ""), nodes[v].get("extrait", "")
                    break
        elif rel == "repris_dans":
            extrait = "renvoi saisi à la main dans data/amendements.yaml"
        elif rel == "vise":
            extrait = f"le texte {s} cite {t} dans ses visas"
        elif rel == "traite_de":
            extrait = (nodes[s].get("extrait", "") or "")[:160] + f"  → concept : {nodes[t].get('label', t)}"
        tid = nodes[s].get("text_id") if nodes[s].get("kind") == "Texte" else nodes.get(s.split('#')[0], {}).get("text_id")
        rows.append({"relation_id": f"{rel}|{s}|{t}", "type": rel, "source": s, "cible": t, "effet": effet,
                     "extrait_version": extrait.replace("\n", " "), "url_pdf": urls.get(tid, "")})
    return rows


def init_sheet():
    nodes, links = load_graph()
    rows = relation_rows(nodes, links)
    for r in rows:
        if r["type"] == "traite_de":      # l'extrait de l'article se trouve sur le nœud Version : on l'ajoute pour l'échantillon
            pass
    full = [r for r in rows if r["type"] in FULL]
    rng = random.Random(2026)
    picked = []
    for typ, n in SAMPLED.items():
        pool = sorted((r for r in rows if r["type"] == typ), key=lambda r: r["relation_id"])
        picked += rng.sample(pool, min(n, len(pool)))
    old = {}
    if SHEET.exists():
        old = {r["relation_id"]: r for r in csv.DictReader(open(SHEET, encoding="utf-8"))}
    out = []
    for i, r in enumerate(full + picked):
        prev = old.get(r["relation_id"], {})
        r["attribue_a"] = prev.get("attribue_a") or MEMBERS[i % 5]
        r["relecture_par"] = prev.get("relecture_par") or MEMBERS[(i + 1) % 5]
        for c in ("page_pdf", "verifie_par", "relu_par", "statut", "remarque"):
            r[c] = prev.get(c, "")
        out.append(r)
    with open(SHEET, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(out)
    print(f"{SHEET.relative_to(ROOT)} : {len(out)} lignes ({len(full)} relations complètes + {len(picked)} en échantillon)")


def sheet_counts():
    c = defaultdict(Counter)
    if SHEET.exists():
        for r in csv.DictReader(open(SHEET, encoding="utf-8")):
            c[r["type"]][(r["statut"] or "").strip().lower() or "non verifie"] += 1
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init", action="store_true")
    args = ap.parse_args()
    if args.init:
        init_sheet()
        return
    nodes, links = load_graph()
    counts = sheet_counts()
    kinds = Counter(n["kind"] for n in nodes.values())
    rel = Counter((nodes[l["source"]]["kind"], l["rel"], nodes[l["target"]]["kind"]) for l in links)
    out = ["# Graphe de connaissances : types, nombres, statut de vérification", "",
           f"_Généré par `python scripts/graph_tableau.py` à partir de `data/graph/graphe.json` ({len(nodes)} nœuds, {len(links)} relations) "
           "et de `eval/verification_graphe.csv`. Aucune ligne n'est marquée « vérifiée » sans qu'une personne l'ait fait dans la feuille._", "",
           "## 1. Nœuds", "", "| Type | Nombre | Origine | Vérification |", "|---|---|---|---|",
           f"| Texte | {kinds['Texte']} | segmentation automatique du Journal officiel + filtre de pertinence | complétude mesurée : `docs/preuves/filtre_completude.md` |",
           f"| Article | {kinds['Article']} | découpage « Art. N » du texte OCR | 7 articles de la loi 90-11 relus sur l'image du PDF (`docs/preuves/verification_pdf.md`) ; numérotation contrôlée : `docs/preuves/arabe_s04.md` |",
           f"| Version | {kinds['Version']} | version initiale (extraction) + versions créées par les textes modificatifs | dates de validité non relues sur PDF ; voir les relations ci-dessous |",
           f"| Concept | {kinds['Concept']} | ontologie écrite à la main (`ontology.py`) | définition, pas une extraction |", "",
           "## 2. Relations", "", "| Relation | De → vers | Nombre | Origine | Vérifiées (PDF) | Erreurs | Non vérifiées |", "|---|---|---|---|---|---|---|"]
    order = list(FULL) + ["vise", "traite_de", "contient", "a_version", "introduit", "remplacee_par"]
    for rname in order:
        for (sk, r, tk), n in rel.items():
            if r != rname:
                continue
            cs = counts.get(r, Counter())
            tot = sum(cs.values())
            if tot:
                ok, bad = cs.get("verifie", 0), cs.get("erreur", 0)
                scope = "toutes" if r in FULL else f"échantillon de {tot}"
                cells = f"{ok} / {tot} ({scope}) | {bad} | {tot - ok - bad} / {tot}"
            else:
                cells = "0 | 0 | tout (non vérifié)"
            out.append(f"| {r} | {sk} → {tk} | {n} | {ORIGIN.get(r, '')} | {cells} |")
    pre = {r: counts[r] for r in SAMPLED if sum(counts.get(r, Counter()).values())}
    out += ["", "## 3. Précision estimée (échantillons relus)", ""]
    for r in SAMPLED:
        cs = counts.get(r, Counter())
        done = cs.get("verifie", 0) + cs.get("erreur", 0)
        out.append(f"* `{r}` : " + (f"{cs.get('verifie', 0)}/{done} relations correctes dans l'échantillon relu → précision ≈ {100 * cs.get('verifie', 0) / done:.0f} %" if done else "échantillon de 20 tiré, pas encore relu"))
    out += ["", "## 4. Comment faire avancer ce tableau", "",
            "1. `python scripts/graph_tableau.py --init` (une seule fois) crée `eval/verification_graphe.csv` : chaque relation est attribuée à un membre (`attribue_a`) et relue par un autre (`relecture_par`).",
            "2. Le membre ouvre le PDF (`url_pdf`), lit le texte modificatif, note la page (`page_pdf`), met `statut = verifie` ou `erreur` et signe (`verifie_par`) ; l'autre membre confirme dans `relu_par`.",
            "3. `python scripts/graph_tableau.py` régénère ce fichier ; commitez le CSV et ce fichier.", ""]
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/graphe_s04.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
