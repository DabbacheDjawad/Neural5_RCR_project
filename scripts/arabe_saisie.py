"""Semaine 4 - Arabe : contrôle de data/saisie_manuelle_ar.yaml et export séparé des articles saisis à la main.

  python scripts/arabe_saisie.py        # valide ; si tout est correct, écrit data/articles/90-11_ar_manuel.jsonl
Code de sortie 1 s'il y a des erreurs (page absente, relecture par la même personne, article illisible sans explication…).
Après l'export : python scripts/build_index.py  (l'index lit tous les data/articles/*.jsonl) puis python scripts/arabe_manquants.py.
"""
import sys

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT


def main():
    entries = ae.load_entries(ROOT / ae.YAML_PATH)
    if not entries:
        sys.exit("data/saisie_manuelle_ar.yaml absent ou vide : lancez d'abord python scripts/arabe_manquants.py")
    errs = ae.validate_entries(entries)
    for e in errs:
        print("ERREUR :", e)
    if errs:
        sys.exit(1)
    fr, _ = ae.load_articles(ROOT)
    n = ae.export_manual(ROOT, entries, fr)
    from collections import Counter
    st = Counter(e["statut"] for e in entries)
    print(f"OK : {n} article(s) exporté(s) dans {ae.OUT_JSONL} | statuts : {dict(st)}")


if __name__ == "__main__":
    main()
