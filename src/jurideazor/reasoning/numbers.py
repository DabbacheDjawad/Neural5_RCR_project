"""Semaine 5 : lecture des quantités dans un article de loi (« quarante quatre (44) heures », « deux jours et demi »).

Sert à deux modules :
  conflicts.py  repérer deux articles qui donnent des valeurs différentes pour la même chose (44 h / 40 h) ;
  tools.py      calculer à partir de la valeur LUE dans l'article (jamais de mémoire).

Principe : le nombre vient du texte. Si le texte n'est pas compris, on rend None (jamais une valeur devinée).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from jurideazor.reasoning.refs import digits_ascii

_UNITS = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
          "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
          "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "quatrevingt": 80}
_WORD = "|".join(sorted((w for w in _UNITS if w != "quatrevingt"), key=len, reverse=True))
# « quatre-vingt-dix », « quarante quatre », « vingt et un », « deux cent », « mille »
NUMBER_WORDS = rf"(?:(?:quatre[\s-]+vingts?|{_WORD}|cent|cents|mille)(?:[\s-]+(?:et[\s-]+)?(?:quatre[\s-]+vingts?|{_WORD}|cent|cents|mille))*)"

UNIT_CANON = {  # forme du texte -> unité canonique
    "heure": "heure", "heures": "heure", "jour": "jour", "jours": "jour", "mois": "mois", "an": "an", "ans": "an",
    "année": "an", "années": "an", "annee": "an", "annees": "an", "semaine": "semaine", "semaines": "semaine", "%": "%",
    "ساعة": "heure", "ساعات": "heure", "يوم": "jour", "يوما": "jour", "أيام": "jour", "ايام": "jour", "شهر": "mois", "شهرا": "mois",
    "أشهر": "mois", "اشهر": "mois", "سنة": "an", "سنوات": "an", "اسبوع": "semaine", "أسبوع": "semaine",
}
_UNIT_ALT = "|".join(sorted((re.escape(u) for u in UNIT_CANON if u != "%"), key=len, reverse=True))


@dataclass(frozen=True)
class Quantity:
    value: float
    unit: str          # unité canonique : heure, jour, mois, an, semaine, %
    raw: str           # fragment lu dans le texte


def words_to_number(text: str) -> float | None:
    """« quarante quatre » -> 44 ; « deux et demi » -> 2.5 ; « quatre-vingt-dix » -> 90. None si le texte n'est pas un nombre."""
    t = text.lower().strip()
    half = 0.0
    m = re.search(r"\s+et\s+demi[e]?$", t)
    if m:
        half, t = 0.5, t[:m.start()]
    t = re.sub(r"quatre[\s-]+vingts?", "quatrevingt", t)
    toks = [x for x in re.split(r"[\s-]+", t) if x and x != "et"]
    if not toks:
        return None
    total = cur = 0
    for tok in toks:
        if tok in _UNITS:
            cur += _UNITS[tok]
        elif tok in ("cent", "cents"):
            cur = (cur or 1) * 100
        elif tok == "mille":
            total += (cur or 1) * 1000
            cur = 0
        else:
            return None
    return float(total + cur) + half


def _num(s: str) -> float:
    return float(digits_ascii(s).replace(",", "."))


_END = r"(?![A-Za-zÀ-ÿ])"      # fin de mot côté latin ; les lettres arabes parasites de l'OCR (« اشهرء ») ne bloquent pas
_PAR = re.compile(rf"(?:{NUMBER_WORDS}\s*)?\(\s*(\d+(?:[.,]\d+)?)\s*\)\s*(?:{_UNIT_ALT}){_END}", re.I)
_WORDS_UNIT = re.compile(rf"\b({NUMBER_WORDS})\s+({_UNIT_ALT}){_END}(\s+et\s+demi[e]?\b)?", re.I)
_DIGITS_UNIT = re.compile(rf"(?<![\w.,])(\d+(?:[.,]\d+)?)\s*(%|{_UNIT_ALT}){_END}", re.I)


def extract_quantities(text: str) -> list[Quantity]:
    """Toutes les quantités chiffrées d'un passage, une seule fois chacune (le nombre entre parenthèses prime sur les mots)."""
    t = digits_ascii(re.sub(r"\s+", " ", text or ""))
    out: list[Quantity] = []
    taken: list[tuple[int, int]] = []

    def free(span):
        return all(span[1] <= a or span[0] >= b for a, b in taken)

    for m in _PAR.finditer(t):
        unit = UNIT_CANON[re.search(rf"({_UNIT_ALT})\s*$", m.group(0), re.I).group(1).lower()]
        out.append(Quantity(_num(m.group(1)), unit, m.group(0).strip()))
        taken.append(m.span())
    for m in _WORDS_UNIT.finditer(t):
        if not free(m.span()):
            continue
        v = words_to_number(m.group(1))
        if v is not None:
            v += 0.5 if m.group(3) else 0.0                      # « deux jours et demi » = 2,5 jours
            out.append(Quantity(v, UNIT_CANON[m.group(2).lower()], m.group(0).strip()))
            taken.append(m.span())
    for m in _DIGITS_UNIT.finditer(t):
        if free(m.span()):
            out.append(Quantity(_num(m.group(1)), "%" if m.group(2) == "%" else UNIT_CANON[m.group(2).lower()], m.group(0).strip()))
            taken.append(m.span())
    return out


def values_by_unit(text: str) -> dict[str, set[float]]:
    res: dict[str, set[float]] = {}
    for q in extract_quantities(text):
        res.setdefault(q.unit, set()).add(q.value)
    return res
