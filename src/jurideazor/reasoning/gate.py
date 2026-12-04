"""Garde-fous AVANT le modèle (semaine 4, cours « RAG » : le refus et qui le décide).

Deux garde-fous valent mieux qu'un : le seuil évite même d'appeler le LLM ; la consigne (règle 7) refuse s'il est appelé.
  G1 périmètre   : la question vise le droit d'un autre pays -> refus, sans recherche ni appel (règle explicite).
  G2 résultats   : la recherche ne renvoie aucun passage -> refus.
  G3 seuil dense : meilleur cosinus E5 < seuil_dense -> refus. À RÉGLER sur le jeu de test (scripts/eval_s4.py --calibrate).
  G4 couverture  : trop peu de mots de la question se retrouvent dans les passages retenus -> refus.
Un seuil trop haut produit des « refus à tort » (question valide refusée), trop bas des « refus ratés » : on mesure les deux.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from jurideazor.reasoning.retrieve import expand_query, tokenize

FOREIGN = [
    "france", "français", "française", "francais", "francaise", "maroc", "marocain", "marocaine", "tunisie", "tunisien", "tunisienne",
    "égypte", "egypte", "égyptien", "canada", "canadien", "québec", "quebec", "belgique", "belge", "suisse", "libye", "libyen",
    "espagne", "espagnol", "italie", "italien", "allemagne", "allemand", "royaume-uni", "angleterre", "états-unis", "etats-unis",
    "usa", "américain", "qatar", "émirats", "emirats", "arabie saoudite", "mauritanie", "turquie", "sénégal", "senegal", "europe",
    "فرنسا", "فرنسي", "المغرب", "مغربي", "تونس", "تونسي", "مصر", "مصري", "كندا", "بلجيكا", "سويسرا", "ليبيا", "اسبانيا",
    "ايطاليا", "المانيا", "السعودية", "الامارات", "قطر", "موريتانيا", "تركيا", "امريكا",
]
ALGERIA = ["algér", "alger", "algeri", "الجزائر", "جزائري"]
_AR = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"})


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).translate(_AR)


_FOREIGN_RE = re.compile(r"(?<!\w)(" + "|".join(re.escape(_fold(w)) for w in FOREIGN) + r")(?!\w)")


def hors_perimetre(question: str) -> str | None:
    """G1 : motif de refus si la question vise le droit d'un autre pays (et pas l'Algérie), sinon None."""
    q = _fold(question)
    m = _FOREIGN_RE.search(q)
    if m and not any(_fold(a) in q for a in ALGERIA):
        return f"la question vise un autre pays (« {m.group(1)} ») : Jurideazor ne couvre que le droit du travail algérien"
    return None


# mots de question sans valeur de recherche (en plus des mots vides de retrieve.STOP)
COVERAGE_STOP = {tokenize(w)[0] for w in ("comment combien quand pourquoi quoi lequel laquelle quels quelles qui où dont "
                                           "ont peuvent faut doit dois puis plus moins tout tous toute toutes si ni car donc mais or cas").split() if tokenize(w)}


def lexical_coverage(question: str, texts: list[str]) -> float:
    """Part des mots (racines) de la question qui apparaissent dans les passages. 0 = aucun mot en commun."""
    qt = set(tokenize(expand_query(question))) - COVERAGE_STOP
    if not qt:
        return 0.0
    pool: set[str] = set()
    for t in texts:
        pool.update(tokenize(t))
    return len(qt & pool) / len(qt)


@dataclass
class Decision:
    answer: bool
    rule: str = ""                    # G1..G4 si refus
    reason: str = ""
    metrics: dict = field(default_factory=dict)


def decide(question: str, hits, seuil_dense: float | None = 0.78, seuil_couverture: float = 0.40,
           check_scope: bool = True) -> Decision:
    """hits : résultats de Retriever.search (attributs .dense, .content). Retourne la décision de répondre ou de refuser."""
    if check_scope:
        why = hors_perimetre(question)
        if why:
            return Decision(False, "G1 périmètre", why)
    if not hits:
        return Decision(False, "G2 résultats", "la recherche ne trouve aucun passage")
    dense = [h.dense for h in hits if h.dense is not None]
    best = max(dense) if dense else None
    cov = lexical_coverage(question, [h.content for h in hits])
    metrics = {"dense_max": best, "couverture": round(cov, 2)}
    if best is not None and seuil_dense is not None and best < seuil_dense:
        return Decision(False, "G3 seuil dense", f"meilleur score E5 {best:.3f} < seuil {seuil_dense}", metrics)
    if cov < seuil_couverture:
        return Decision(False, "G4 couverture", f"seuls {cov:.0%} des mots de la question figurent dans les passages (seuil {seuil_couverture:.0%})", metrics)
    return Decision(True, metrics=metrics)
