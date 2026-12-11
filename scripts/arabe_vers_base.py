"""Semaine 5 - Met dans la BASE les 13 articles arabes saisis à la main (ils n'étaient que dans l'index).

  python scripts/arabe_vers_base.py --check     # dit combien d'articles diffèrent, ne modifie rien
  python scripts/arabe_vers_base.py             # met à jour data/jurideazor.sqlite (idempotent)

À faire APRÈS la relecture par un second membre (python scripts/arabe_saisie.py doit passer), puis committer la base.
Ne pas lancer en même temps qu'un autre membre modifie data/jurideazor.sqlite (fichier binaire : pas de fusion possible, voir docs/SEMAINE_05.md).
"""
import argparse
import sqlite3

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT, load_config


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    rows = ae.manual_rows(ROOT)
    if not rows:
        raise SystemExit("data/articles/90-11_ar_manuel.jsonl absent : lancer python scripts/arabe_saisie.py")
    conn = sqlite3.connect(load_config()["paths"]["db"])
    diff = ae.db_differences(conn, rows)
    print(f"{len(rows)} article(s) saisi(s) à la main ; la base diffère pour {len(diff)} : {', '.join(f'{n} ({w})' for n, w in diff) or 'aucun'}")
    if args.check or not diff:
        return
    done, same = ae.sync_manual_to_db(conn, rows)
    print(f"base mise à jour : {done} article(s) modifié(s), {same} déjà à jour. Committer data/jurideazor.sqlite.")


if __name__ == "__main__":
    main()
