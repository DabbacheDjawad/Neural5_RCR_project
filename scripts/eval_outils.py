"""Semaine 5 - Jeu de test des OUTILS (aucun appel au modèle, résultat identique à chaque lancement) -> docs/preuves/outils_s05.md.

  python scripts/eval_outils.py

Chaque ligne de eval/outils_test.csv donne un outil, ses arguments et la valeur attendue, que l'on peut recalculer à la main à partir du texte
de l'article (colonne « explication »). Le script rejoue l'outil sur la VRAIE base (data/jurideazor.sqlite + index des passages) et compare.
Les cas T02 à T06 et T13 dépendent de la table « relations » (semaine 3) : si la base n'est pas à jour, ils échouent, et c'est voulu :
l'outil ne doit pas deviner une durée légale quand il ne sait pas si l'article 22 est abrogé.
"""
import csv
import json
import sqlite3
import sys

from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.legal import LegalKB
from jurideazor.reasoning.retrieve import Retriever
from jurideazor.reasoning.tools import ToolBox


def dig(d: dict, path: str):
    for k in path.split("."):
        d = d[k]
    return d


def main() -> int:
    cfg = load_config()
    kb = LegalKB(sqlite3.connect(cfg["paths"]["db"]), cfg["paths"]["data_dir"] / "amendements.yaml")
    box = ToolBox(kb, Retriever.from_cfg(cfg, use_dense=False))
    rows = list(csv.DictReader(open(ROOT / "eval" / "outils_test.csv", encoding="utf-8")))
    L = ["# Jeu de test des outils (semaine 5)", "", "| id | Outil | Arguments | Attendu | Obtenu | Verdict |", "|---|---|---|---|---|---|"]
    ok_n = 0
    for r in rows:
        res = box.call(r["outil"], json.loads(r["arguments"]))
        exp = json.loads(r["attendu"])
        good, got = True, []
        for path, want in exp.items():
            try:
                val = res.ok if path == "ok" else dig(res.as_dict(), path)
            except KeyError:
                val = None
            got.append(f"{path} = {val}")
            good &= (val == want)
        ok_n += good
        L.append(f"| {r['id']} | {r['outil']} | `{r['arguments']}` | `{r['attendu']}` | {'; '.join(got)}" + ("" if res.ok else f" ({res.error[:60]})") + f" | {'✓' if good else '**✗**'} |")
    L += ["", f"**{ok_n} / {len(rows)} cas corrects.**", "",
          "Chaque valeur attendue se recalcule à la main à partir du texte de l'article (colonne « explication » de `eval/outils_test.csv`). "
          "Un outil qui ne comprend pas le texte REFUSE (ok = false) au lieu de deviner : T09 et T12 vérifient ce comportement."]
    out = ROOT / "docs" / "preuves" / "outils_s05.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[-4:-2]))
    print(f"écrit {out.relative_to(ROOT)}")
    return 0 if ok_n == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
