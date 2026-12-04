"""Base SQLite -> base de faits du moteur (semaine 4).

Entrées (tables remplies en semaine 3 par scripts/build_versions.py) :
  texts, articles, article_versions, relations, et data/amendements.yaml (renvois « article abrogé -> où la règle est reprise »).
Sortie : une liste de faits (tuples). Voir rules.PREDICATES pour le vocabulaire (prédicat, arité, sens).

Le « date d'effet » d'un texte (4e argument de texte/6) n'est pas la date de signature mais, quand on la connaît,
la date à laquelle il a produit un effet dans la base (début de ses versions, ou fin des versions qu'il abroge).
Exemple : l'ordonnance 97-03, signée le 1997-01-11, prend effet le 1997-03-12 (art. 9 : deux mois après publication).
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from jurideazor.db import NORM_RANK
from jurideazor.reasoning.refs import canon_no, digits_ascii

LAW_REF = "loi:90-11"
OPEN_END = "9999-12-31"   # valid_to vide (version toujours en vigueur) ; permet de comparer des chaînes ISO
FAR_PAST = "0001-01-01"   # valid_from vide

Fact = tuple


def text_ref(text_type: str | None, number: str | None) -> str | None:
    return f"{text_type}:{number}" if text_type and number else None


def numerals_signature(content: str | None) -> str:
    """Nombres écrits « en toutes lettres puis entre parenthèses » : « six (06) mois » -> '6'. Triés, séparés par des virgules.

    Sert à repérer une divergence FR/AR (art. 18 : « dix (10) mois » en FR, « ستة (06) أشهر » en AR).
    """
    t = digits_ascii(content or "")
    nums = sorted(int(x) for x in re.findall(r"\(\s*0*(\d{1,4})\s*\)", t))
    return ",".join(str(n) for n in nums)


def relations_ready(conn) -> bool:
    """Vrai si la semaine 3 a été exécutée (relations + versions multiples)."""
    n = conn.execute("SELECT count(*) FROM relations WHERE relation IN ('modifie','complete','abroge')").fetchone()[0]
    return bool(n)


def _effect_dates(conn) -> dict[int, str]:
    eff: dict[int, str] = {}
    for tid, d in conn.execute("""SELECT source_text_id, MIN(valid_from) FROM article_versions
                                  WHERE source_text_id IS NOT NULL AND valid_from IS NOT NULL GROUP BY 1"""):
        eff[tid] = d
    for tid, d in conn.execute("""SELECT r.src_text_id, MIN(v.valid_to)
                                  FROM relations r
                                  JOIN articles a ON a.text_ref = r.target_text_ref AND a.article_no = r.target_article
                                  JOIN article_versions v ON v.article_id = a.id AND v.status = 'abrogee'
                                  WHERE r.relation = 'abroge' AND v.valid_to IS NOT NULL GROUP BY 1"""):
        eff[tid] = min(d, eff.get(tid, d))
    return eff


def load_renvois(path: str | Path | None) -> list[Fact]:
    """data/amendements.yaml : textes: [{ref: 'ordonnance:97-03', renvois: {'22': 'art. 2', ...}}] (loi 90-11 -> nouveau texte)."""
    if not path or not Path(path).exists():
        return []
    conf = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    out = []
    for t in conf.get("textes", []):
        for old, new in (t.get("renvois") or {}).items():
            out.append(("repris_dans", LAW_REF, canon_no(str(old)), t["ref"], canon_no(re.sub(r"(?i)^art\.?\s*", "", str(new)))))
    return out


def load_facts(conn, amendements_path: str | Path | None = None) -> list[Fact]:
    facts: set[Fact] = set()
    eff = _effect_dates(conn)
    rel_sources = {r[0] for r in conn.execute("SELECT DISTINCT src_text_id FROM relations")}
    ids_ref: dict[int, str] = {}
    for tid, ttype, tnum, sdate, rank, circ, rel in conn.execute(
            """SELECT id, text_type, text_number, sign_date, norm_rank, is_circular, relevance FROM texts
               WHERE lang = 'fr' AND text_number IS NOT NULL ORDER BY id"""):
        ref = text_ref(ttype, tnum)
        if not ref:
            continue
        if not (rel == "keep" or tid in rel_sources or tid in eff or ref == LAW_REF):
            continue
        if ref in ids_ref.values():
            continue
        ids_ref[tid] = ref
        facts.add(("texte", ref, ttype, tnum, eff.get(tid) or sdate or "", rank or NORM_RANK.get(ttype, 9), int(bool(circ))))

    arts = conn.execute("""SELECT a.text_ref, a.article_no, v.id, v.lang, v.valid_from, v.valid_to, v.status, v.source_text_id, v.content
                           FROM articles a JOIN article_versions v ON v.article_id = a.id""").fetchall()
    for ref, no, vid, lang, vfrom, vto, status, src, content in arts:
        no = canon_no(no)
        facts.add(("article", ref, no))
        facts.add(("version", vid, ref, no, lang, vfrom or FAR_PAST, vto or OPEN_END, status))
        facts.add(("nombres", vid, numerals_signature(content)))
        if src in ids_ref:
            facts.add(("introduit", vid, ids_ref[src]))
        if ref not in ids_ref.values() and not any(f[0] == "texte" and f[1] == ref for f in facts):
            t, _, n = ref.partition(":")
            facts.add(("texte", ref, t, n, "", NORM_RANK.get(t, 9), 0))

    for src, rel, tref, tart in conn.execute(
            "SELECT src_text_id, relation, target_text_ref, target_article FROM relations WHERE relation IN ('modifie','complete','abroge')"):
        if src in ids_ref and tart:
            facts.add((rel, ids_ref[src], tref, canon_no(tart)))
    facts.update(load_renvois(amendements_path))
    return sorted(facts, key=lambda f: tuple(str(x) for x in f))
