"""Semaine 5 - Relecture du graphe sur le PDF : réconcilier « 55 » et « 95 », suivre l'avancement, contrôler la traçabilité.

  python scripts/graph_verif.py                       # écrit docs/preuves/graphe_s05.md ; code de sortie 1 si la feuille est incohérente
  python scripts/graph_verif.py --todo Moncef         # liste les lignes que Moncef doit encore vérifier / relire (avec lien PDF et extrait)
  python scripts/graph_verif.py --producteur modifie,complete,abroge,repris_dans=Siradj
                                                      # signale les lignes vérifiées par la personne qui a PRODUIT la relation

Retour de l'enseignant (semaine 4, priorité haute n° 2) : « le rapport donne 0 relation relue sur 55 (modifie, complète, abroge, repris_dans) et la
contribution de Djaouad mentionne une feuille de 95 relations : réconciliez ces deux nombres. Preuve attendue : un tableau par type de relation
(relations, corrigées, k/n), chaque ligne relue par un autre membre que celui qui l'a produite, et les relations fausses corrigées dans la base. »

Réconciliation : la feuille eval/verification_graphe.csv contient 95 lignes = les 55 relations « fortes » (toutes relues, une par une) + deux ÉCHANTILLONS
tirés au sort (20 « vise » + 20 « traite_de », trop nombreuses pour tout relire) qui servent à estimer une précision. Ce ne sont pas deux nombres
contradictoires : 55 est la population à relire intégralement, 95 la taille de la feuille.

Règles de traçabilité contrôlées (le script ne marque JAMAIS une ligne « verifie » : seule la personne qui a regardé le PDF le fait) :
  - statut ∈ {verifie, erreur} ; vide = pas encore vérifié ;
  - une ligne vérifiée porte la page du PDF (page_pdf) et le nom de celui qui l'a vérifiée (verifie_par) ;
  - relu_par est une AUTRE personne que verifie_par ; un nom à remplir (« NOM… ») n'est pas une relecture ;
  - une ligne « erreur » a une remarque ; une fois la base corrigée, la remarque commence par « CORRIGÉ : » (et dit où).
"""
import argparse
import csv
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict

from jurideazor.arabic_entry import is_placeholder
from jurideazor.config import ROOT

SHEET = ROOT / "eval" / "verification_graphe.csv"
STRONG = ("modifie", "complete", "abroge", "repris_dans")
SAMPLED = ("vise", "traite_de")
MEMBERS = {"djawad", "oussama", "amin", "siradj", "moncef"}


def norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c)).strip()


def person(s: str) -> str:
    s = norm(s)
    return next((m for m in MEMBERS if s.startswith(m)), s)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def check_line(r: dict, producers: dict[str, str]) -> list[str]:
    errs = []
    st, who, rev = norm(r["statut"]), r["verifie_par"], r["relu_par"]
    if st not in ("", "verifie", "erreur"):
        errs.append(f"statut « {r['statut']} » inconnu (attendu : verifie, erreur ou vide)")
    if st in ("verifie", "erreur"):
        if not r["page_pdf"].strip():
            errs.append("page_pdf manquante : où a-t-on regardé ?")
        if not who.strip() or is_placeholder(who):
            errs.append("verifie_par manquant")
        elif person(who) not in MEMBERS:
            errs.append(f"verifie_par « {who} » n'est pas un membre de l'équipe")
        if person(who) == producers.get(r["type"]):
            errs.append(f"vérifiée par {who}, qui a PRODUIT ce type de relation : à faire vérifier par un autre")
    if st == "erreur" and not r["remarque"].strip():
        errs.append("erreur sans remarque (dire pourquoi la relation est fausse)")
    if rev.strip():
        if is_placeholder(rev):
            errs.append(f"relu_par « {rev} » : nom à remplir, pas une relecture")
        elif person(rev) == person(who):
            errs.append("relu_par = verifie_par : la relecture doit être faite par une AUTRE personne")
        elif st == "":
            errs.append("relu_par rempli alors que la ligne n'est pas vérifiée")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--todo", metavar="PRENOM")
    ap.add_argument("--producteur", default="", help="type1,type2=Prénom (qui a produit ces relations ; contrôle l'indépendance de la vérification)")
    args = ap.parse_args()
    if not SHEET.exists():
        sys.exit("eval/verification_graphe.csv absent : python scripts/graph_tableau.py --init")
    rows = list(csv.DictReader(open(SHEET, encoding="utf-8")))
    producers = {}
    for part in filter(None, args.producteur.split(";")):
        types, _, name = part.partition("=")
        producers.update({t.strip(): norm(name) for t in types.split(",")})

    if args.todo:
        me = person(args.todo)
        print(f"Lignes de {args.todo} :\n")
        for r in rows:
            if person(r["attribue_a"]) == me and not norm(r["statut"]):
                print(f"[À VÉRIFIER] {r['relation_id']}\n   PDF : {r['url_pdf']}\n   extrait : {r['extrait_version'][:200]}\n")
            elif person(r["relecture_par"]) == me and norm(r["statut"]) and not r["relu_par"].strip():
                print(f"[À RELIRE]   {r['relation_id']} (vérifiée par {r['verifie_par']}, page {r['page_pdf']}, statut {r['statut']})\n   PDF : {r['url_pdf']}\n")
        return 0

    problems = [(r["relation_id"], e) for r in rows for e in check_line(r, producers)]
    by_type: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r)

    def counts(rs):
        c = Counter(norm(r["statut"]) for r in rs)
        n = len(rs)
        corr = sum(1 for r in rs if norm(r["statut"]) == "erreur" and re.match(r"\s*corrig", norm(r["remarque"])))
        relues = sum(1 for r in rs if norm(r["statut"]) and r["relu_par"].strip() and not is_placeholder(r["relu_par"]))
        return n, c["verifie"], c["erreur"], n - c["verifie"] - c["erreur"], relues, corr

    L = ["# Relecture du graphe sur le PDF (semaine 5)", "", "## 1. Réconciliation « 55 » et « 95 »", "",
         "| Ensemble | Lignes de la feuille | Pourquoi |", "|---|---|---|"]
    n_strong = sum(len(by_type[t]) for t in STRONG)
    n_samp = sum(len(by_type[t]) for t in SAMPLED)
    L += [f"| Relations fortes ({', '.join(STRONG)}) | **{n_strong}** | population à relire **en entier** : c'est le « 55 » du rapport de la semaine 4 |",
          f"| Échantillons ({' + '.join(f'{len(by_type[t])} {t}' for t in SAMPLED)}) | **{n_samp}** | tirage au sort (graine fixe) : sert à estimer une précision, pas à tout relire |",
          f"| **Feuille** | **{len(rows)}** | = {n_strong} + {n_samp} : le « 95 » du rapport |", "",
          "## 2. Avancement par type de relation", "",
          "k/n = relations vérifiées sur le PDF / relations de la feuille. « Corrigées » = relations fausses dont la correction dans la base est notée.", "",
          "| Type | Lignes (n) | Vérifiées | Erreurs trouvées | Corrigées | Non vérifiées | Relues par un 2e membre | k/n vérifiées |", "|---|---|---|---|---|---|---|---|"]
    tot = [0] * 6
    for t in STRONG + SAMPLED:
        if t not in by_type:
            continue
        n, v, e, nv, rel, cor = counts(by_type[t])
        tot = [a + b for a, b in zip(tot, (n, v, e, nv, rel, cor))]
        L.append(f"| {t} | {n} | {v} | {e} | {cor} | {nv} | {rel} | **{v + e}/{n}** |")
    L.append(f"| **Total** | **{tot[0]}** | **{tot[1]}** | **{tot[2]}** | **{tot[5]}** | **{tot[3]}** | **{tot[4]}** | **{tot[1] + tot[2]}/{tot[0]}** |")
    strong_rs = [r for t in STRONG for r in by_type[t]]
    n, v, e, nv, rel, cor = counts(strong_rs)
    L += ["", f"**Relations fortes : {v + e}/{n} contrôlées sur le PDF** ({e} fausse(s) trouvée(s), {cor} corrigée(s)), {rel}/{n} relues par un second membre."]

    L += ["", "## 3. Précision estimée sur les échantillons", "",
          "| Type | Contrôlées | Correctes | Précision | Intervalle de confiance à 95 % (Wilson) |", "|---|---|---|---|---|"]
    for t in SAMPLED:
        rs = by_type.get(t, [])
        ok = sum(1 for r in rs if norm(r["statut"]) == "verifie")
        done = ok + sum(1 for r in rs if norm(r["statut"]) == "erreur")
        if done:
            lo, hi = wilson(ok, done)
            L.append(f"| {t} | {done} | {ok} | {100 * ok / done:.0f} % | {100 * lo:.0f} % à {100 * hi:.0f} % |")
        else:
            L.append(f"| {t} | 0 | — | non mesurée | — |")

    L += ["", "## 4. Qui doit encore quoi", "", "| Membre | À vérifier | À relire |", "|---|---|---|"]
    for m in sorted(MEMBERS):
        todo = sum(1 for r in rows if person(r["attribue_a"]) == m and not norm(r["statut"]))
        reread = sum(1 for r in rows if person(r["relecture_par"]) == m and norm(r["statut"]) and not (r["relu_par"].strip() and not is_placeholder(r["relu_par"])))
        L.append(f"| {m.capitalize()} | {todo} | {reread} |")
    L += ["", "Détail pour un membre : `python scripts/graph_verif.py --todo Prénom`."]

    errs = [r for r in rows if norm(r["statut"]) == "erreur"]
    L += ["", "## 5. Relations fausses trouvées", ""]
    if errs:
        L += ["| Relation | Remarque | Corrigée dans la base ? |", "|---|---|---|"]
        L += [f"| {r['relation_id']} | {r['remarque'][:140]} | {'oui' if re.match(r'\s*corrig', norm(r['remarque'])) else '**à corriger**'} |" for r in errs]
        L += ["", "Où corriger : `modifie / complete / abroge / repris_dans` → `data/amendements.yaml` (opérations, `operations_manuelles`, renvois) puis "
                  "`python scripts/build_versions.py && python scripts/build_graph.py` ; `vise / traite_de` → filtres de `scripts/build_graph.py`. "
                  "Noter ensuite dans `remarque` : « CORRIGÉ : <où et comment> »."]
    else:
        L += ["Aucune pour l'instant."]
    L += ["", "## 6. Contrôles de traçabilité", ""]
    L += [f"- `{rid}` : {e}" for rid, e in problems] or ["- aucun problème de traçabilité"]
    out = ROOT / "docs" / "preuves" / "graphe_s05.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"écrit {out.relative_to(ROOT)} : feuille {len(rows)} = {n_strong} + {n_samp} ; relations fortes contrôlées {v + e}/{n} ; {len(problems)} problème(s) de traçabilité")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
