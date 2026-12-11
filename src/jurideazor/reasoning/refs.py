"""Références et conventions partagées par tout le module de raisonnement.

- libellés de textes et d'articles : « loi 90-11 art. 12 » ;
- format de citation imposé au modèle : « [loi 90-11 art. 12] » (copié de l'en-tête du passage) ;
- lecture des citations dans une réponse (pour les contrôles) ;
- phrase de refus (FR / AR) et sa détection ;
- ContextItem : un passage donné au modèle, avec sa référence, sa version et son état juridique.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

TYPE_LABELS = {
    "loi": "loi", "loi_organique": "loi organique", "ordonnance": "ordonnance",
    "decret_legislatif": "décret législatif", "decret_executif": "décret exécutif",
    "decret_presidentiel": "décret présidentiel", "decret": "décret",
    "arrete": "arrêté", "arrete_interministeriel": "arrêté interministériel",
    "circulaire": "circulaire", "instruction": "instruction",
}


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


_LABEL_TO_TYPE = {_fold(v): k for k, v in TYPE_LABELS.items()}
_TYPE_ALT = "|".join(sorted((re.escape(k) for k in _LABEL_TO_TYPE), key=len, reverse=True))

ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

REFUS = {
    "fr": "Je ne trouve pas la réponse dans les textes fournis.",
    "ar": "لا أجد الإجابة في النصوص المقدمة.",
}
_REFUS_MARKERS = ("je ne trouve pas", "لا أجد الإجابة", "لا اجد الاجابة", "لا أجد الاجابة")


def digits_ascii(text: str) -> str:
    """Chiffres arabes-indiens -> chiffres 0-9."""
    return text.translate(ARABIC_INDIC)


def is_refusal(text: str) -> bool:
    t = _fold(text.strip()[:160]) if text else ""
    return any(_fold(m) in t for m in _REFUS_MARKERS)


_REF_IN_TEXT = re.compile(r"\b(" + "|".join(sorted(TYPE_LABELS, key=len, reverse=True)) + r"):(\d{2,4}-\d{1,3})\b")


def prettify(text: str) -> str:
    """'loi:90-11 art. 22 abrogé par ordonnance:97-03' -> 'loi 90-11 art. 22 abrogé par ordonnance 97-03' (phrases lues par l'humain)."""
    return _REF_IN_TEXT.sub(lambda m: label(f"{m.group(1)}:{m.group(2)}"), text)


def type_from_label(label_text: str) -> str | None:
    """'Décret exécutif' -> 'decret_executif' (accents et majuscules ignorés), None si inconnu."""
    return _LABEL_TO_TYPE.get(_fold(label_text.strip()))


def split_ref(ref: str) -> tuple[str, str]:
    t, _, n = ref.partition(":")
    return t, n


def label(ref: str, no: str | None = None) -> str:
    """'loi:90-11', '12' -> 'loi 90-11 art. 12'."""
    t, n = split_ref(ref)
    base = f"{TYPE_LABELS.get(t, t.replace('_', ' '))} {n}".strip()
    return f"{base} art. {no}" if no else base


def cite(ref: str, no: str | None = None) -> str:
    return f"[{label(ref, no)}]"


def canon_no(no: str | None) -> str | None:
    """Forme canonique d'un numéro d'article : '12bis' -> '12 bis', '73 - 4' -> '73-4', '1er' -> '1'."""
    if no is None:
        return None
    s = digits_ascii(str(no)).strip().strip("].,;:")
    s = re.sub(r"\s*-\s*", "-", s)
    s = re.sub(r"(\d)(bis|ter|quater)\b", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).lower()
    s = re.sub(r"^(\d+)er$", r"\1", s)
    return s


def base_no(no: str | None) -> int | None:
    m = re.match(r"\d+", no or "")
    return int(m.group()) if m else None


@dataclass(frozen=True)
class Citation:
    ref: str | None          # 'loi:90-11' (None si seulement « art. 12 » sans texte)
    no: str | None           # '12', '12 bis', '73-4'
    raw: str


_NUM = r"\d{1,3}(?:\s*-\s*\d{1,3})?(?:\s*(?:bis|ter|quater))?"
_TEXT_RE = re.compile(rf"(?P<type>{_TYPE_ALT})\s+(?:n°\s*)?(?P<num>\d{{2,4}}\s*-\s*\d{{1,3}})", re.I)
_ART_RE = re.compile(rf"\b(?:art(?:icle|\.)?s?)\s*(?P<no>{_NUM}(?:\s*(?:,|et|و)\s*{_NUM})*)", re.I)
_BRACKET_RE = re.compile(r"\[([^\[\]]{3,160})\]")


def parse_citations(answer: str) -> list[Citation]:
    """Toutes les citations « [loi 90-11 art. 12 ; art. 12 bis] » d'une réponse.

    Un crochet sans nom de texte (« [art. 12 bis] ») hérite du dernier texte cité.
    """
    out: list[Citation] = []
    last_ref: str | None = None
    for m in _BRACKET_RE.finditer(digits_ascii(answer)):
        for seg in re.split(r"[;؛]", m.group(1)):
            seg = _fold(seg)          # sans accents ni majuscules : « Décret législatif » = « decret legislatif »
            tm = _TEXT_RE.search(seg)
            if tm:
                t = _LABEL_TO_TYPE[tm.group("type")]
                num = re.sub(r"\s*-\s*", "-", tm.group("num"))
                last_ref = f"{t}:{num}"
            am = _ART_RE.search(seg)
            if not (tm or am):
                continue
            if am:
                nos = [canon_no(x) for x in re.split(r"\s*(?:,|et|و)\s*", am.group("no"))]
                for no in nos:
                    out.append(Citation(last_ref, no, seg.strip()))
            else:
                out.append(Citation(last_ref, None, seg.strip()))
    return out


@dataclass
class ContextItem:
    """Un passage donné au modèle."""
    ref: str                         # 'loi:90-11'
    no: str | None                   # numéro d'article (None = texte non découpé)
    lang: str
    content: str
    date: str = ""                   # début de validité de la version (ou date du texte)
    etat: str = "non_suivi"          # en_vigueur | abrogee | non_suivi
    url: str = ""
    origin: str = "recherche"        # recherche | regle_actuelle | complement | texte_abrogeant
    notes: list[str] = field(default_factory=list)
    score: float | None = None
    flags: list[str] = field(default_factory=list)   # S5 : 'divergence_fr_ar', 'conflit_valeurs'... (lus par explain.py)

    @property
    def key(self) -> tuple[str, str | None]:
        return (self.ref, canon_no(self.no))

    def header(self) -> str:
        etat = {"en_vigueur": "EN VIGUEUR", "abrogee": "ABROGÉ", "non_suivi": "version non suivie"}.get(self.etat, self.etat)
        d = f" | texte du {self.date}" if self.date else ""
        return f"[{label(self.ref, self.no)}{d} | {etat}]"
