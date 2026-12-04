"""Outils d'évaluation partagés (semaine 4) : lecture du jeu de test et correspondance article attendu / article trouvé.

Le jeu de test est eval/questions_test.csv (30 questions). Colonnes ajoutées en semaine 4 (vides pour les 12 questions d'origine) :
  cle_attendue       'loi:90-11#22;ordonnance:97-03#2' : article(s) qui répondent À LA DATE de la question
  cles_equivalentes  autres articles qui traitent du même sujet (ancienne / nouvelle rédaction) : comptent pour la RECHERCHE seule
  article_interdit   articles qu'il ne faut PAS donner comme règle en vigueur à cette date (abrogé, pas encore créé)
  regle_testee       règle(s) R1..R16 ou garde-fou G1..G4 mis à l'épreuve
  jeu                « dev » (12 questions d'origine, qui ont servi à régler la recherche) ou « test » (18 écrites ensuite, jamais utilisées pour régler)
Pour les 12 questions d'origine, seule la colonne article_attendu (numéros d'articles de la loi 90-11) existe : correspondance « large » sur le numéro de base.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from jurideazor.reasoning.refs import canon_no

Key = tuple


def load_questions(root: Path, jeu: str = "all") -> list[dict]:
    rows = list(csv.DictReader(open(Path(root) / "eval" / "questions_test.csv", encoding="utf-8")))
    return [r for r in rows if jeu == "all" or r.get("jeu", "dev") == jeu]


def _parse_keys(cell: str) -> list[Key]:
    return [(x.split("#")[0].strip(), canon_no(x.split("#")[1])) for x in (cell or "").split(";") if "#" in x]


def legacy_keys(cell: str) -> list[Key]:
    """Format de la semaine 1 : '73;73-2;73-4' ou '12 (version 1990) ; 12 bis' -> numéros d'articles de la loi 90-11."""
    if not (cell or "").strip():
        return []
    main = cell.split("(")[0] if "version" in cell else cell
    return [("loi:90-11", canon_no(n)) for n in re.findall(r"(?<![\d-])(\d{1,3}(?:-\d{1,2})?(?: bis)?)(?![\d])", main)]


def answer_keys(q: dict) -> tuple[list[Key], bool]:
    """(clés, large) : articles attendus dans la réponse. large=True : on compare le numéro de base (format semaine 1)."""
    keys = _parse_keys(q.get("cle_attendue", ""))
    return (keys, False) if keys else (legacy_keys(q.get("article_attendu", "")), True)


def retrieval_keys(q: dict) -> tuple[list[Key], bool]:
    """Clés acceptées pour la recherche seule : attendues + équivalentes (la recherche ne connaît pas la date)."""
    keys, loose = answer_keys(q)
    return keys + _parse_keys(q.get("cles_equivalentes", "")), loose


def forbidden_keys(q: dict) -> list[Key]:
    return _parse_keys(q.get("article_interdit", ""))


def key_matches(ref: str | None, no: str | None, key: Key, loose: bool = False) -> bool:
    kref, kno = key
    if ref is not None and kref is not None and ref != kref:
        return False
    a, b = canon_no(no), canon_no(kno)
    if a == b:
        return True
    if loose:
        ba, bb = re.match(r"\d+", a or ""), re.match(r"\d+", b or "")
        return bool(ba and bb and ba.group() == bb.group())
    return False


def first_rank(hits, keys: list[Key], loose: bool = False) -> int | None:
    """Rang (1 = premier) du premier résultat qui correspond à une clé attendue, sinon None."""
    for i, h in enumerate(hits, 1):
        if any(key_matches(h.ref, h.no, k, loose) for k in keys):
            return i
    return None
