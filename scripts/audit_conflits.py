"""Semaine 5 - Audit de cohérence de la base (versions et conflits) -> docs/preuves/conflits_s05.md.

  python scripts/audit_conflits.py            # écrit le rapport, code de sortie 1 s'il reste une ERREUR structurelle
  python scripts/audit_conflits.py --stdout   # affiche au lieu d'écrire

A lancer après chaque mise à jour du corpus (scripts/maj_corpus.py) et avant chaque évaluation.
Les « alertes » ne bloquent pas : ce sont des points à relire sur le PDF (divergences FR/AR, opérations saisies à la main).
"""
import argparse
import sqlite3
import sys

from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.conflicts import audit_corpus, audit_markdown
from jurideazor.reasoning.facts import relations_ready


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    conn = sqlite3.connect(cfg["paths"]["db"])
    stats = {
        "articles (texte, numéro)": conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0],
        "versions d'articles": conn.execute("SELECT COUNT(*) FROM article_versions").fetchone()[0],
        "relations": conn.execute("SELECT COUNT(*) FROM relations").fetchone()[0],
    }
    findings = audit_corpus(conn, cfg["paths"]["data_dir"] / "amendements.yaml")
    if not relations_ready(conn):
        from jurideazor.reasoning.conflicts import AuditFinding
        findings.insert(0, AuditFinding(
            "base sans versions", "erreur", "data/jurideazor.sqlite",
            "la table « relations » est vide : lancer scripts/build_versions.py (semaine 3) puis committer la base ; "
            "sans cela les règles R1 à R5 (version en vigueur à une date) ne s'appliquent pas"))
    md = audit_markdown(findings, stats)
    if args.stdout:
        print(md)
    else:
        out = ROOT / "docs" / "preuves" / "conflits_s05.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"écrit {out.relative_to(ROOT)}")
    n_err = sum(1 for f in findings if f.severity == "erreur")
    print(f"{n_err} erreur(s), {sum(1 for f in findings if f.severity == 'alerte')} alerte(s)")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
