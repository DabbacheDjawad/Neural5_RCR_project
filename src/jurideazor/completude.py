"""Complétude et filtre sur un échantillon INDÉPENDANT (semaine 4).

Idée : le sommaire imprimé en tête de chaque Journal officiel liste tous ses textes. Il est lu par un mécanisme différent de celui qui
découpe le corps du JO (segment.py) et de celui qui juge la pertinence (filter/labor.py) : c'est donc une référence indépendante.
  1. complétude   : combien de textes du sommaire ont été retrouvés par la segmentation ? (ex. : 97-01 et 97-02 perdus avant même le filtre)
  2. filtre       : sur les textes du sommaire que des humains ont étiquetés « pertinent / non pertinent » (eval/filter_sample_independant.csv),
                    rappel et précision du filtre, avec intervalle de confiance (Wilson), les textes non segmentés comptant comme manqués.
"""
from __future__ import annotations

import math
import re
from pathlib import Path

from jurideazor.extract.clean import clean_page
from jurideazor.extract.segment import segment_issue
from jurideazor.filter.labor import classify
from jurideazor.reasoning.refs import type_from_label

_TYPES = r"Loi organique|Loi|Ordonnance|Décret législatif|Décret présidentiel|Décret exécutif|Décret|Arrêté interministériel|Arrêté|Décision|Circulaire|Instruction"
ENTRY_RE = re.compile(rf"^\s*({_TYPES})\s+(?:n°|no|N°|n\s*°)\s*(\d{{2,4}}\s*-\s*\d{{1,3}})\b(.*)$", re.I)
NEW_ENTRY_RE = re.compile(rf"^\s*({_TYPES})\b", re.I)


def split_pages(raw: str) -> list[tuple[int, str]]:
    parts = re.split(r"<<<PAGE (\d+)>>>", raw)
    return [(int(parts[i]), parts[i + 1]) for i in range(1, len(parts), 2)]


def sommaire_entries(raw: str, max_page: int = 3) -> tuple[list[dict], int]:
    """Textes numérotés listés dans les premières pages du JO + nombre d'entrées sans numéro (nominations, non normatives)."""
    entries, unnumbered = [], 0
    for page, text in split_pages(raw):
        if page > max_page:
            break
        lines = [l for l in text.splitlines() if l.strip()]
        for i, l in enumerate(lines):
            m = ENTRY_RE.match(l)
            if m:
                title = l.strip()
                j = i + 1
                while j < len(lines) and not NEW_ENTRY_RE.match(lines[j]) and j < i + 4:
                    title += " " + lines[j].strip()
                    j += 1
                entries.append({"type": type_from_label(m.group(1)) or m.group(1).lower(), "number": re.sub(r"\s*-\s*", "-", m.group(2)), "title": title})
            elif NEW_ENTRY_RE.match(l) and re.search(r"\bdu\b", l):
                unnumbered += 1
    seen, uniq = set(), []
    for e in entries:                       # le sommaire peut répéter une entrée (suite sur la page suivante)
        k = (e["type"], e["number"])
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return uniq, unnumbered


def segment_texts(raw: str, lang: str = "fr") -> list[dict]:
    pages = [(n, clean_page(t, lang)) for n, t in split_pages(raw)]
    out = []
    for s in segment_issue(pages, lang):
        d = classify(s.title, s.body, s.section, s.text_type, lang)
        out.append({"type": s.text_type, "number": s.text_number, "title": s.title, "decision": d.relevance, "score": d.score})
    return out


def issue_report(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8")
    entries, unnumbered = sommaire_entries(raw)
    segs = segment_texts(raw)
    by_key = {(s["type"], s["number"]): s for s in segs}
    for e in entries:
        s = by_key.get((e["type"], e["number"]))
        e["segmente"] = s is not None
        e["decision"] = s["decision"] if s else "non segmenté"
        # jugement du filtre sur le seul titre du sommaire (utile pour les textes perdus) : même fonction, corps = titre
        e["decision_titre"] = classify(e["title"], e["title"], None, e["type"], "fr").relevance
    return {"file": path.name, "entries": entries, "unnumbered": unnumbered, "segments": len(segs)}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def filter_metrics(rows: list[dict]) -> dict:
    """rows : lignes annotées (gold = oui/non). Les textes non segmentés comptent comme NON retenus par le filtre."""
    pos = [r for r in rows if r["gold"] == "oui"]
    neg = [r for r in rows if r["gold"] == "non"]
    kept = lambda r: r["decision_filtre"] in ("keep", "review")
    tp = sum(1 for r in pos if kept(r))
    lost_seg = sum(1 for r in pos if r["decision_filtre"] == "non segmenté")
    fp = sum(1 for r in neg if r["decision_filtre"] == "keep")
    seg_pos = [r for r in pos if r["decision_filtre"] != "non segmenté"]
    return {"n": len(rows), "positifs": len(pos), "negatifs": len(neg), "rappel_chaine": (tp, len(pos), wilson(tp, len(pos))),
            "rappel_filtre_seul": (sum(1 for r in seg_pos if kept(r)), len(seg_pos), wilson(sum(1 for r in seg_pos if kept(r)), len(seg_pos))),
            "perdus_avant_filtre": lost_seg, "faux_keep": fp, "precision_keep": (sum(1 for r in rows if r["decision_filtre"] == "keep" and r["gold"] == "oui"),
                                                                                      sum(1 for r in rows if r["decision_filtre"] == "keep"))}
