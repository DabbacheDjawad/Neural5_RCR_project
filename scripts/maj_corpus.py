"""Semaine 5 - Mise à jour du corpus : liste ce qu'il reste à collecter et à examiner -> docs/preuves/maj_s05.md.

  python scripts/maj_corpus.py                 # rapport
  python scripts/maj_corpus.py --since 2024    # numéros du JO manquants depuis 2024

Ce script ne modifie ni la base ni data/amendements.yaml : il prépare le travail humain.
Procédure complète d'une mise à jour (docs/SEMAINE_05.md, section « Mettre à jour le corpus ») :
  1. python -m jurideazor download   puis   python -m jurideazor process      (nouveaux numéros)
  2. python scripts/maj_corpus.py                                              (candidats modificatifs)
  3. un membre LIT le texte sur le PDF, ajoute l'entrée dans data/amendements.yaml (avec la page), un autre la relit
  4. python scripts/build_versions.py  puis  python scripts/build_graph.py  puis  python scripts/build_index.py
  5. python scripts/audit_conflits.py  et  pytest                              (la base reste cohérente)
"""
import argparse
import sqlite3

import yaml

from jurideazor.config import ROOT, load_config
from jurideazor.maj import detect_amending_candidates, nouveaux_numeros


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", type=int, help="année de départ pour les numéros manquants (défaut : dernière année de la base)")
    args = ap.parse_args()
    cfg = load_config()
    conn = sqlite3.connect(cfg["paths"]["db"])
    conf = yaml.safe_load((cfg["paths"]["data_dir"] / "amendements.yaml").read_text(encoding="utf-8")) or {}
    known = {t["ref"] for t in conf.get("textes", [])}

    cands = detect_amending_candidates(conn, known)
    found_known = {c.ref for c in cands if c.known}
    miss = nouveaux_numeros(conn, cfg["paths"]["data_dir"] / "joradp_index.csv", args.since)

    L = ["# Mise à jour du corpus (semaine 5)", "",
         "## 1. Numéros du Journal officiel pas encore dans la base", ""]
    if miss:
        L += ["| Année | Numéros FR manquants | Nombre |", "|---|---|---|"]
        L += [f"| {y} | {', '.join(map(str, ns[:25]))}{' …' if len(ns) > 25 else ''} | {len(ns)} |" for y, ns in miss.items()]
        L += ["", "À télécharger avec `python -m jurideazor download` (robots.txt respecté, fréquence limitée) : décision d'équipe, pas automatique."]
    else:
        L += ["Aucun : la base contient tous les numéros FR de l'index pour la période demandée."]

    L += ["", "## 2. Textes qui ressemblent à un texte modifiant la loi 90-11", "",
          f"Signaux : S1 titre, S2 corps. **Rappel sur les textes déjà connus : {len(found_known)}/{len(known)}** "
          f"({', '.join(sorted(found_known)) or 'aucun'}). Non retrouvés : {', '.join(sorted(known - found_known)) or 'aucun'} "
          "(extraction abîmée : voir docs/preuves/filtre_independant.md).", "",
          "| Déjà dans amendements.yaml | Texte | JO (année/n°) | Page PDF | Signaux | Titre |", "|---|---|---|---|---|---|"]
    L += [f"| {'oui' if c.known else '**non, à examiner**'} | {c.ref} | {c.year}/{c.number} | {c.page or '?'} | {', '.join(c.signals)} | {c.title} |" for c in cands]
    new = [c for c in cands if not c.known]
    L += ["", f"**{len(new)} candidat(s) à examiner** : un membre lit le texte sur le PDF ; s'il modifie vraiment la loi 90-11, il ajoute une entrée "
              "dans `data/amendements.yaml` (avec la page), un autre membre la relit, puis on relance la procédure (en-tête de ce script).",
          "", "Précision : un candidat n'est PAS une modification établie (un arrêté « relatif à l'application » de la loi sort aussi). C'est une file de lecture."]
    out = ROOT / "docs" / "preuves" / "maj_s05.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"écrit {out.relative_to(ROOT)} : {sum(map(len, miss.values()))} numéro(s) manquant(s), {len(new)} candidat(s), rappel {len(found_known)}/{len(known)}")


if __name__ == "__main__":
    main()
