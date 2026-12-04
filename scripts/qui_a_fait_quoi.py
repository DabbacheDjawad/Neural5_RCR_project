"""Semaine 4 - « Qui a fait quoi » : une seule liste, tirée de l'historique Git (ce qui a été PRODUIT, pas les responsabilités).

  python scripts/qui_a_fait_quoi.py                       # tout l'historique
  python scripts/qui_a_fait_quoi.py --since 2026-11-27    # depuis une date (ex. début de semaine)
Écrit docs/QUI_A_FAIT_QUOI.md : par membre, ses commits (hash, date, message) et les fichiers touchés. Les noms Git sont rapprochés des membres
par docs/membres.yaml (facultatif : « Djawad: [DabbacheDjawad, Dabbache Djawad] ») ; un nom inconnu est listé tel quel, un membre sans commit est dit sans commit.
"""
import argparse
import subprocess
from collections import defaultdict

import yaml

from jurideazor.config import ROOT

MEMBRES = ["Djawad", "Oussama", "Amin", "Siradj", "Moncef"]


def git_log(since: str | None = None, repo=ROOT) -> list[dict]:
    cmd = ["git", "-C", str(repo), "log", "--no-merges", "--date=short", "--pretty=format:@@%h|%an|%ae|%ad|%s", "--numstat"]
    if since:
        cmd.append(f"--since={since}")
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    commits = []
    for line in out.splitlines():
        if line.startswith("@@"):
            h, an, ae, d, s = line[2:].split("|", 4)
            commits.append({"hash": h, "author": an, "email": ae, "date": d, "subject": s, "files": [], "added": 0, "deleted": 0})
        elif line.strip() and commits:
            a, dl, f = line.split("\t", 2)
            commits[-1]["files"].append(f)
            commits[-1]["added"] += int(a) if a.isdigit() else 0
            commits[-1]["deleted"] += int(dl) if dl.isdigit() else 0
    return commits


def member_of(author: str, email: str, aliases: dict[str, list[str]]) -> str:
    a = author.lower()
    for m, names in aliases.items():
        if a == m.lower() or any(a == n.lower() or n.lower() in (email or "").lower() for n in names):
            return m
    return author


def build(commits: list[dict], aliases: dict[str, list[str]]) -> dict[str, list[dict]]:
    by = defaultdict(list)
    for c in commits:
        by[member_of(c["author"], c["email"], aliases)].append(c)
    return by


def render(by: dict, members: list[str], since: str | None) -> str:
    out = ["# Qui a fait quoi (tiré de l'historique Git)", "",
           f"_Généré par `python scripts/qui_a_fait_quoi.py`{' --since ' + since if since else ''}. Une ligne = un commit réel ; rien n'est déclaré à la main._", "",
           "| Membre | Commits | Fichiers distincts touchés | Lignes + / − | Dernier commit |", "|---|---|---|---|---|"]
    for m in members + sorted(k for k in by if k not in members):
        cs = by.get(m, [])
        files = {f for c in cs for f in c["files"]}
        out.append(f"| {m} | {len(cs)} | {len(files)} | +{sum(c['added'] for c in cs)} / −{sum(c['deleted'] for c in cs)} | " +
                   (f"{cs[0]['date']} ({cs[0]['hash']})" if cs else "**aucun commit**") + " |")
    for m in members + sorted(k for k in by if k not in members):
        cs = by.get(m, [])
        out += ["", f"## {m}", ""]
        if not cs:
            out.append("Aucun commit sur la période.")
        for c in cs:
            shown = ", ".join(c["files"][:6]) + (f" … (+{len(c['files']) - 6})" if len(c["files"]) > 6 else "")
            out.append(f"* `{c['hash']}` {c['date']} — {c['subject']} — _{shown}_")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since")
    args = ap.parse_args()
    al = ROOT / "docs/membres.yaml"
    aliases = yaml.safe_load(al.read_text(encoding="utf-8")) if al.exists() else {}
    md = render(build(git_log(args.since), aliases or {}), MEMBRES, args.since)
    (ROOT / "docs/QUI_A_FAIT_QUOI.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
