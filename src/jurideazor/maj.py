"""Semaine 5 - Mise à jour du corpus : quoi collecter, quoi examiner.

Une loi change : un nouveau numéro du Journal officiel peut modifier un article de la loi 90-11. Ce module ne décide jamais seul
(le droit est trop sensible) : il PRÉPARE le travail humain.

  nouveaux_numeros   numéros de l'index JORADP absents de la base (à télécharger avec « python -m jurideazor download »)
  candidats          textes de la base qui ont l'allure d'un texte modifiant la loi 90-11 et qui ne sont pas encore dans
                     data/amendements.yaml (à lire, puis à ajouter AVEC la page du PDF, puis scripts/build_versions.py)

Détection : deux signaux sur le texte français.
  S1  le TITRE dit « modifiant / complétant / abrogeant ... la loi n° 90-11 »
  S2  le CORPS contient « les articles N ... de la loi n° 90-11 ... sont modifiés / complétés / abrogés / rédigés »
Mesure (docs/preuves/maj_s05.md) : rappel sur les textes déjà connus de data/amendements.yaml.
"""
from __future__ import annotations

import csv
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

LAW = r"loi\s+n\s*[°o]?\s*90\s*[-‑–]\s*11"
VERB = r"(?:modifi\w*|compl[ée]t\w*|abrog\w*|r[ée]dig\w*)"
S1 = re.compile(rf"{VERB}[^.]{{0,120}}?\b{LAW}", re.I)
S2A = re.compile(rf"articles?\s+[\d\s,;à\-et]*(?:bis|ter|\d)[^.]{{0,40}}?(?:de\s+la\s+)?{LAW}[^.]{{0,260}}?\b(?:est|sont)\s+{VERB}", re.I)
S2B = re.compile(rf"\b{VERB}[^.]{{0,260}}?articles?\s+[\d\s,;à\-et]*\d[^.]{{0,40}}?{LAW}", re.I)


@dataclass
class Candidate:
    ref: str
    year: int
    number: int
    page: int | None
    title: str
    signals: list[str]
    known: bool
    url: str


def _flat(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "")


def detect_amending_candidates(conn: sqlite3.Connection, known_refs: set[str]) -> list[Candidate]:
    out = []
    for tid, ttype, tnum, title, body, year, number, page, url in conn.execute(
            """SELECT t.id, t.text_type, t.text_number, t.title, t.body, i.year, i.number, t.page_start, i.url
               FROM texts t JOIN issues i ON i.id = t.issue_id WHERE t.lang = 'fr' AND t.text_type IS NOT NULL"""):
        title_f, body_f = _flat(title), _flat(body)
        sig = []
        if S1.search(title_f):
            sig.append("S1 titre")
        if S2A.search(body_f) or S2B.search(body_f):
            sig.append("S2 corps")
        if sig:
            ref = f"{ttype}:{tnum}" if tnum else f"{ttype}:?"
            out.append(Candidate(ref, year, number, page, title_f[:140], sig, ref in known_refs, url or ""))
    return sorted(out, key=lambda c: (c.known, c.year, c.number))


def nouveaux_numeros(conn: sqlite3.Connection, index_csv: str | Path, since_year: int | None = None) -> dict[int, list[int]]:
    """Numéros FR de l'index JORADP qui ne sont pas dans la base (année -> liste de numéros)."""
    have = {(y, n) for y, n in conn.execute("SELECT year, number FROM issues WHERE edition = 'fr'")}
    if since_year is None:
        since_year = max((y for y, _ in have), default=0)
    missing: dict[int, list[int]] = {}
    with open(index_csv, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            y, n = int(row["year"]), int(row["issue"])
            if y >= since_year and row.get("edition_fr") == "1" and (y, n) not in have:
                missing.setdefault(y, []).append(n)
    return {y: sorted(v) for y, v in sorted(missing.items())}
