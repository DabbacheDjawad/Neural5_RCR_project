"""Contrôles APRÈS le modèle (semaine 4, cours « RAG » : vérifier la réponse).

  V1 citation   chaque article cité figure parmi les passages donnés (sinon : citation inventée) ; une réponse sans citation est signalée
  V2 abrogé     un article abrogé à la date de la question ne doit pas être cité comme règle actuelle
  V3 nombres    chaque nombre de la réponse figure dans les passages, les notes, la question ou la date (sinon : nombre inventé)
  V4 phrases    (option, +1 appel au modèle) chaque phrase est-elle soutenue par les passages ? OUI/NON
Aucun contrôle n'est parfait : une alerte signale, elle ne tranche pas. On compte les alertes dans l'évaluation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from jurideazor.reasoning.prompts import clip, estimate_tokens
from jurideazor.reasoning.refs import ContextItem, canon_no, digits_ascii, is_refusal, label, parse_citations

ABROGATION_WORDS = ("abrog", "remplac", "ألغ", "نسخ", "لم يعد")


@dataclass
class Alert:
    kind: str            # citation_fausse | sans_citation | article_abroge_cite | nombre_absent | phrase_non_soutenue
    detail: str
    severity: str = "erreur"      # erreur | avertissement


@dataclass
class Verification:
    alerts: list[Alert] = field(default_factory=list)
    n_citations: int = 0
    n_numbers: int = 0

    @property
    def ok(self) -> bool:
        return not any(a.severity == "erreur" for a in self.alerts)

    def count(self, kind: str) -> int:
        return sum(1 for a in self.alerts if a.kind == kind)


_BRACKETS = re.compile(r"\[[^\[\]]{3,160}\]")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMBER = re.compile(r"(?<![\w/.-])\d+(?:[.,]\d+)?(?![\w-])")


def _norm_number(s: str) -> str:
    s = s.replace(",", ".")
    s = re.sub(r"^0+(?=\d)", "", s)
    return s.rstrip("0").rstrip(".") if "." in s else s


def numbers_in(text: str) -> set[str]:
    t = digits_ascii(text)
    t = re.sub(r"(?<=\d)[ \u202f.](?=\d{3}(?!\d))", "", t)          # 2.000 / 2 000 -> 2000
    return {_norm_number(m) for m in _NUMBER.findall(t)}


def check_citations(answer: str, items: Iterable[ContextItem], abrogated: Iterable[tuple[str, str]] = ()) -> list[Alert]:
    items = list(items)
    allowed = {it.key for it in items}
    allowed_nos = {it.key[1] for it in items}
    allowed_refs = {it.ref for it in items}
    abrogated = {(r, canon_no(n)) for r, n in abrogated}
    cits = parse_citations(answer)
    alerts: list[Alert] = []
    if not cits:
        return [Alert("sans_citation", "la réponse ne cite aucun article")]
    mentions_abrogation = any(w in answer.lower() for w in ABROGATION_WORDS)
    for c in cits:
        if c.no is None:
            if c.ref not in allowed_refs:
                alerts.append(Alert("citation_fausse", f"texte cité absent des passages : {label(c.ref)}"))
            continue
        key = (c.ref, c.no)
        if c.ref is None:
            ok = c.no in allowed_nos
        else:
            ok = key in allowed or (c.ref in allowed_refs and (c.ref, None) in allowed)
        if ok:
            continue
        if key in abrogated and not mentions_abrogation:
            alerts.append(Alert("article_abroge_cite", f"{label(c.ref, c.no)} est abrogé à la date de la question mais cité sans le dire"))
        elif key not in abrogated:
            alerts.append(Alert("citation_fausse", f"{label(c.ref, c.no) if c.ref else 'art. ' + c.no} ne figure dans aucun passage fourni"))
    return alerts


def check_numbers(answer: str, items: Iterable[ContextItem], question: str = "", extra: Iterable[str] = ()) -> tuple[list[Alert], int]:
    items = list(items)
    body = _BRACKETS.sub(" ", answer)
    body = re.sub(r"(?m)^\s*\d+[.)]\s+", "", body)                    # numérotation de liste « 1. »
    pool_text = " ".join([question, *extra] + [f"{it.content} {it.date} {label(it.ref, it.no)} {' '.join(it.notes)}" for it in items])
    pool = numbers_in(pool_text)
    pool_dates = set(_DATE.findall(pool_text))
    alerts = []
    for d in _DATE.findall(body):
        if d not in pool_dates:
            alerts.append(Alert("nombre_absent", f"la date {d} ne figure dans aucun passage ni dans les notes"))
    body_nodate = _DATE.sub(" ", body)
    found = numbers_in(body_nodate)
    for n in sorted(found - pool, key=lambda x: (len(x), x)):
        alerts.append(Alert("nombre_absent", f"le nombre {n} ne figure dans aucun passage fourni"))
    return alerts, len(found)


def split_sentences(answer: str) -> list[str]:
    body = _BRACKETS.sub("", answer)
    parts = re.split(r"(?<=[.!?؟])\s+|\n+", body)
    return [p.strip() for p in parts if len(p.strip()) > 12]


def check_sentences_llm(answer: str, items: Iterable[ContextItem], llm, max_sentences: int = 6, max_chars: int = 600) -> list[Alert]:
    """V4 (option) : un second appel demande, phrase par phrase, si les passages la soutiennent."""
    sents = split_sentences(answer)[:max_sentences]
    if not sents:
        return []
    passages = "\n\n".join(f"[{label(it.ref, it.no)}] {clip(it.content, max_chars)}" for it in items)
    prompt = (f"PASSAGES :\n{passages}\n\nPHRASES :\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(sents, 1)) +
              "\n\nPour chaque phrase, réponds OUI si les passages la soutiennent entièrement, NON sinon. "
              "Format strict, une ligne par phrase : « 1:OUI » ou « 1:NON ». Rien d'autre.")
    system = "Tu vérifies si des phrases sont soutenues par des passages de loi. Tu ne réponds que par OUI ou NON."
    out = llm.generate(prompt, system=system)
    alerts = []
    for m in re.finditer(r"(\d+)\s*[:.)-]\s*(OUI|NON)", out.upper()):
        i = int(m.group(1)) - 1
        if m.group(2) == "NON" and 0 <= i < len(sents):
            alerts.append(Alert("phrase_non_soutenue", sents[i], "avertissement"))
    return alerts


def verify(answer: str, items: Iterable[ContextItem], question: str = "", abrogated: Iterable[tuple[str, str]] = (),
           extra: Iterable[str] = (), llm=None) -> Verification:
    """Vérifie une réponse. Un refus n'a rien à vérifier. llm : si fourni, active V4 (un appel de plus)."""
    items = list(items)
    if is_refusal(answer):
        return Verification()
    v = Verification()
    v.n_citations = len(parse_citations(answer))
    v.alerts += check_citations(answer, items, abrogated)
    na, v.n_numbers = check_numbers(answer, items, question, extra)
    v.alerts += na
    if llm is not None:
        v.alerts += check_sentences_llm(answer, items, llm)
    return v
