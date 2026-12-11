"""Semaine 5 - Citer les sources : une « fiche source » par article utilisé, vérifiable en un clic.

Pour chaque article donné au modèle, l'utilisateur doit pouvoir voir :
  - le TEXTE EXACT (les deux éditions FR et AR quand elles existent : jamais une édition choisie en silence) ;
  - sa VERSION (en vigueur / abrogé, valable du ... au ...) ;
  - sa PROVENANCE : texte d'origine, numéro du Journal officiel, plage de pages du PDF, lien vers le PDF ;
  - s'il est CITÉ dans la réponse (et sinon : simplement consulté).
Et chaque citation écrite par le modèle est rapprochée d'une fiche : une citation sans fiche est signalée « non fondée »
(c'est le même contrôle que verify.py, présenté à l'utilisateur).

Limite assumée : la base enregistre la plage de pages du TEXTE (début et fin dans le PDF), pas la page de chaque article.
Le lien ouvre donc le PDF à la première page du texte ; la page exacte de l'article reste à trouver à la lecture.
"""
from __future__ import annotations

import html
import re
import sqlite3
from dataclasses import dataclass, field

from jurideazor.reasoning.refs import ContextItem, canon_no, label, parse_citations, split_ref


@dataclass
class SourceCard:
    id: str                              # ancre HTML : src-1, src-2...
    ref: str
    no: str | None
    label: str
    etat: str
    version_from: str = ""
    version_to: str = ""
    texts: dict[str, str] = field(default_factory=dict)       # {'fr': ..., 'ar': ...}
    shown_lang: str = "fr"
    jo: dict = field(default_factory=dict)                     # {year, number, edition, page_start, page_end, url, url_page}
    origin: str = "recherche"
    notes: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    cited: bool = False

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _jo_for_text(conn: sqlite3.Connection, text_id: int | None) -> dict:
    if text_id is None:
        return {}
    r = conn.execute("""SELECT i.year, i.number, i.edition, t.page_start, t.page_end, COALESCE(t.source_url, i.url)
                        FROM texts t JOIN issues i ON i.id = t.issue_id WHERE t.id = ?""", (text_id,)).fetchone()
    return _jo_dict(r)


def _jo_dict(r) -> dict:
    if not r:
        return {}
    year, number, edition, p0, p1, url = r
    return {"year": year, "number": number, "edition": edition, "page_start": p0, "page_end": p1, "url": url or "",
            "url_page": f"{url}#page={p0}" if url and p0 else (url or ""),
            "label": f"JO {'arabe' if edition == 'ar' else 'français'} {year} n° {number}" + (f", pages PDF {p0}-{p1}" if p0 else "")}


def _jo_for_ref(conn: sqlite3.Connection, ref: str, lang: str) -> dict:
    """Pour un texte absent de article_versions (décret, ordonnance modificative...) : on le retrouve par son type et son numéro."""
    t, n = split_ref(ref)
    r = conn.execute("""SELECT i.year, i.number, i.edition, t.page_start, t.page_end, COALESCE(t.source_url, i.url)
                        FROM texts t JOIN issues i ON i.id = t.issue_id
                        WHERE t.text_type = ? AND t.text_number = ? AND t.lang = ? ORDER BY t.page_start LIMIT 1""", (t, n, lang)).fetchone()
    return _jo_dict(r)


def _versions(conn: sqlite3.Connection, ref: str, no: str, date_ref: str) -> dict[str, dict]:
    """Version de chaque édition en vigueur à la date (ou la plus proche si l'article est abrogé)."""
    out: dict[str, dict] = {}
    for lang in ("fr", "ar"):
        rows = conn.execute("""SELECT v.content, v.valid_from, v.valid_to, v.status, v.source_text_id
                               FROM articles a JOIN article_versions v ON v.article_id = a.id
                               WHERE a.text_ref = ? AND a.article_no = ? AND v.lang = ? ORDER BY v.valid_from""", (ref, no, lang)).fetchall()
        pick = None
        for r in rows:
            if (r[1] or "0001-01-01") <= date_ref < (r[2] or "9999-12-31"):
                pick = r
        if pick is None and rows:
            pick = rows[-1]
        if pick:
            out[lang] = {"content": pick[0], "from": pick[1] or "", "to": pick[2] or "", "status": pick[3], "text_id": pick[4]}
    return out


def build_sources(a, conn: sqlite3.Connection) -> list[SourceCard]:
    """a : Answer. Une fiche par ContextItem, dans l'ordre du contexte ; `cited` d'après les crochets de la réponse."""
    cites = parse_citations(a.text or "")
    cards: list[SourceCard] = []
    for i, it in enumerate(a.items, 1):
        no = canon_no(it.no)
        vers = _versions(conn, it.ref, no, a.date_ref) if no else {}
        texts = {l: v["content"] for l, v in vers.items()} or {it.lang: it.content}
        main = vers.get(it.lang) or next(iter(vers.values()), None)
        jo = _jo_for_text(conn, main["text_id"]) if main else {}
        if not jo:
            jo = _jo_for_ref(conn, it.ref, it.lang)
        if not jo and it.url:
            jo = {"url": it.url, "url_page": it.url, "label": "source : " + it.url}
        card = SourceCard(f"src-{i}", it.ref, no, label(it.ref, no), it.etat, main["from"] if main else it.date,
                          main["to"] if main else "", texts, it.lang, jo, it.origin, list(it.notes), list(it.flags),
                          cited=any(c.no == no and (c.ref in (None, it.ref)) for c in cites))
        cards.append(card)
    return cards


def citation_report(a, cards: list[SourceCard]) -> list[dict]:
    """Chaque citation écrite par le modèle -> la fiche qui la fonde, ou « non fondée »."""
    out = []
    for c in parse_citations(a.text or ""):
        match = next((k for k in cards if k.no == c.no and c.ref in (None, k.ref)), None)
        out.append({"citation": c.raw, "fiche": match.id if match else None, "statut": "fondée" if match else "non fondée"})
    return out


_CITE = re.compile(r"\[([^\[\]]{3,160})\]")


def link_citations(text: str, cards: list[SourceCard]) -> str:
    """Texte de la réponse en HTML : chaque [citation] devient un lien vers sa fiche (et reste visible si elle est non fondée)."""
    class _A:                                    # mini-réponse pour réutiliser citation_report sur un crochet isolé
        def __init__(self, t): self.text = t
    out, pos = [], 0
    for m in _CITE.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        rep = citation_report(_A(m.group(0)), cards)
        if rep and all(r["fiche"] for r in rep):
            out.append(f'<a class="cite" href="#{rep[0]["fiche"]}">{html.escape(m.group(0))}</a>')
        else:
            out.append(f'<span class="cite bad" title="aucune fiche source ne fonde cette citation">{html.escape(m.group(0))}</span>')
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out).replace("\n", "<br>")
