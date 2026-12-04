"""Tests semaine 4 : « qui a fait quoi » tiré de l'historique Git.

Lancer : python -m pytest tests/test_week4_quiquoi.py -q       (demande git dans le PATH)
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def git(repo, *args, **env):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env={**os.environ, **env})


def test_who_did_what_from_a_real_git_history(tmp_path):
    from qui_a_fait_quoi import build, git_log, render
    git(tmp_path, "init", "-q")
    for name, email, fname in [("Djawad D", "d@x.dz", "engine.py"), ("Oussama O", "o@x.dz", "rules.py"), ("Oussama O", "o@x.dz", "legal.py")]:
        (tmp_path / fname).write_text("x", encoding="utf-8")
        git(tmp_path, "add", fname)
        git(tmp_path, "-c", "user.name=" + name, "-c", "user.email=" + email, "commit", "-q", "-m", f"S4: {fname}")
    commits = git_log(repo=tmp_path)
    assert len(commits) == 3
    by = build(commits, {"Djawad": ["Djawad D"], "Oussama": ["o@x.dz"]})
    md = render(by, ["Djawad", "Oussama", "Amin"], None)
    assert "| Djawad | 1 | 1 |" in md and "| Oussama | 2 | 2 |" in md and "| Amin | 0 | 0 |" in md
    assert "**aucun commit**" in md and "S4: rules.py" in md
