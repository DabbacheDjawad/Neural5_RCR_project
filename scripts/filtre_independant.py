"""Semaine 4 - Filtre et segmentation sur un échantillon INDÉPENDANT : le sommaire de chaque Journal officiel (demandé par l'enseignant).

  python scripts/filtre_independant.py completude   # textes du sommaire retrouvés / perdus par la segmentation -> docs/preuves/filtre_completude.md
  python scripts/filtre_independant.py sample       # écrit eval/filter_sample_independant.csv : à étiqueter à la main (colonne gold = oui / non)
  python scripts/filtre_independant.py eval         # rappel et précision avec intervalle de confiance, une fois gold rempli
Pourquoi le sommaire : il est lu autrement que le corps du JO (segmentation) et autrement que le filtre ; les textes manqués jusqu'ici
(91-29, 97-02, 97-03) l'ont été avant ou pendant le filtre : seul un échantillon qui ne dépend pas d'eux peut le dire.
"""
import csv
import sys
from collections import Counter

from jurideazor.completude import filter_metrics, issue_report
from jurideazor.config import ROOT

SAMPLE = ROOT / "eval" / "filter_sample_independant.csv"
COLS = ["jo", "type", "numero", "titre", "segmente", "decision_filtre", "decision_titre", "gold", "annotateur", "relecteur", "remarque"]


def reports():
    files = sorted((ROOT / "data/text/fr").glob("*/F*.txt"))
    return [issue_report(p) for p in files]


def completude():
    reps = reports()
    out = ["# Complétude de la segmentation et du filtre sur le sommaire des JO", "",
           "_Généré par `python scripts/filtre_independant.py completude` : le sommaire de chaque JO (édition française) sert de référence indépendante._", "",
           "| JO | Textes numérotés au sommaire | Retrouvés par la segmentation | Perdus | Perdus jugés pertinents (titre)¹ |", "|---|---|---|---|---|"]
    tot_e = tot_f = tot_lost = tot_rel = 0
    lost_list = []
    for r in reps:
        e = r["entries"]
        found = [x for x in e if x["segmente"]]
        lost = [x for x in e if not x["segmente"]]
        rel = [x for x in lost if x["decision_titre"] in ("keep", "review")]
        tot_e += len(e); tot_f += len(found); tot_lost += len(lost); tot_rel += len(rel)
        out.append(f"| {r['file']} | {len(e)} | {len(found)} | {len(lost)} | {len(rel)} |")
        lost_list += [(r["file"], x) for x in lost]
    out += [f"| **Total** | **{tot_e}** | **{tot_f}** ({100 * tot_f / max(1, tot_e):.0f} %) | **{tot_lost}** | **{tot_rel}** |", "",
            "¹ le titre du sommaire passé dans le même filtre (`keep` ou `review`).", "", "## Textes du sommaire perdus par la segmentation", "",
            "| JO | Texte | Jugement du filtre sur le titre | Titre |", "|---|---|---|---|"]
    for f, x in lost_list:
        out.append(f"| {f} | {x['type']} {x['number']} | {x['decision_titre']} | {x['title'][:110]} |")
    if not lost_list:
        out.append("| — | aucun | — | — |")
    out += ["", "Attention : le sommaire contient aussi des rectificatifs et des rappels (ex. « décret n° 82-217 », « (rectificatif) ») qui ne sont pas de vrais textes manqués : "
            "**relire chaque ligne perdue** dans le PDF avant de la compter.",
            "", "Lecture : un texte pertinent perdu ici est perdu **avant** le filtre : améliorer le filtre ne le retrouve pas, il faut corriger `segment.py`.",
            f"Les {sum(r['unnumbered'] for r in reps)} entrées sans numéro (nominations, mises à la retraite…) ne sont pas comptées.", ""]
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/filtre_completude.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


def sample():
    old = {}
    if SAMPLE.exists():
        old = {(r["jo"], r["type"], r["numero"]): r for r in csv.DictReader(open(SAMPLE, encoding="utf-8"))}
    rows = []
    for r in reports():
        for x in r["entries"]:
            prev = old.get((r["file"], x["type"], x["number"]), {})
            rows.append({"jo": r["file"], "type": x["type"], "numero": x["number"], "titre": x["title"][:200], "segmente": "oui" if x["segmente"] else "non",
                         "decision_filtre": x["decision"], "decision_titre": x["decision_titre"], "gold": prev.get("gold", ""),
                         "annotateur": prev.get("annotateur", ""), "relecteur": prev.get("relecteur", ""), "remarque": prev.get("remarque", "")})
    with open(SAMPLE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
    print(f"{SAMPLE.relative_to(ROOT)} : {len(rows)} textes. Étiquetez la colonne gold : oui = relève du droit du travail / relations de travail, non = sinon. "
          "Jugez le TITRE et le texte du JO, pas la décision du filtre (cachez-la si possible) ; un second membre relit (colonne relecteur).")


def evaluate():
    if not SAMPLE.exists():
        sys.exit("lancez d'abord : python scripts/filtre_independant.py sample")
    rows = [r for r in csv.DictReader(open(SAMPLE, encoding="utf-8")) if r["gold"].strip().lower() in ("oui", "non")]
    for r in rows:
        r["gold"] = r["gold"].strip().lower()
    total = sum(1 for _ in csv.DictReader(open(SAMPLE, encoding="utf-8")))
    if not rows:
        sys.exit(f"aucune ligne étiquetée sur {total} : remplissez la colonne gold")
    m = filter_metrics(rows)
    f = lambda t: f"{t[0]}/{t[1]} = {100 * t[0] / max(1, t[1]):.0f} % (IC 95 % : {100 * t[2][0]:.0f}–{100 * t[2][1]:.0f} %)"
    out = ["# Filtre : mesure sur un échantillon indépendant (sommaire des JO)", "",
           f"Textes étiquetés : {m['n']} / {total} ({m['positifs']} pertinents, {m['negatifs']} non pertinents).", "",
           "| Mesure | Résultat |", "|---|---|",
           f"| **Rappel de la chaîne** (segmentation + filtre) : pertinents retenus (keep ou review) | {f(m['rappel_chaine'])} |",
           f"| Rappel du filtre seul (sur les textes que la segmentation a retrouvés) | {f(m['rappel_filtre_seul'])} |",
           f"| Pertinents perdus avant le filtre (non segmentés) | {m['perdus_avant_filtre']} |",
           f"| Précision de « keep » | {m['precision_keep'][0]}/{m['precision_keep'][1]} |", "",
           "Les textes non segmentés comptent comme manqués : le rappel de la chaîne est le chiffre qui compte pour l'utilisateur."]
    (ROOT / "docs/preuves/filtre_independant.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "completude"
    {"completude": completude, "sample": sample, "eval": evaluate}.get(cmd, lambda: sys.exit(__doc__))()
