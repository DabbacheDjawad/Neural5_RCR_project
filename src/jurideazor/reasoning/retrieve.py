"""Recherche des passages (semaine 4) : BM25 + embeddings E5 (multilingue), fusionnés, avec expansion des abréviations.

- BM25 : mots-clés (accents et casse ignorés, racine de 5 lettres en FR, « ال » retiré en AR).
- Dense : multilingual-e5 (vecteurs déjà calculés par scripts/build_index.py dans data/index/<modèle>.npy).
  Si le modèle n'est pas installé, la recherche continue en BM25 seul (le résultat l'indique : Hit.dense = None).
- Fusion : Reciprocal Rank Fusion (RRF, k = 60) des deux classements.
- Un résultat = un article (la version FR et la version AR du même article sont réunies).
Les scores bruts (cosinus E5, score BM25) sont conservés : le seuil de refus (gate.py) en a besoin.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
from rank_bm25 import BM25Okapi

from jurideazor.reasoning.refs import canon_no

DEFAULT_MODEL = "intfloat/multilingual-e5-small"

ABBREVIATIONS = {
    "cdd": "contrat de travail à durée déterminée",
    "cdi": "contrat de travail à durée indéterminée",
    "snmg": "salaire national minimum garanti",
    "jo": "journal officiel",
}
SYNONYMS = [  # (motif, mots ajoutés) : vocabulaire de la vie courante -> vocabulaire de la loi
    (r"\b(licenci\w*|renvoy\w*|vir[ée]\w*|mis? à la porte)\b", "licenciement faute grave"),
    (r"\bd[ée]missionn\w*\b", "démission"),
    (r"\bcong[ée]s? pay[ée]s?\b", "congé annuel rémunéré"),
    (r"\bsalaire minimum\b", "salaire national minimum garanti"),
    (r"\bpr[ée]avis\b", "délai-congé préavis"),
    (r"\bheures? sup\w*\b", "heures supplémentaires"),
    (r"\bperiode d.?essai\b|\bpériode d.?essai\b", "période d'essai"),
]

AR_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": ""})
STOP = set("le la les de des du un une et en à a au aux pour par sur dans est sont il elle qui que quel quelle quels quelles "
           "ce cette ces se sa son ses ou ne pas peut être l d qu n s y on avec".split()) | set(
           "في من على الى إلى عن ما هو هي هل التي الذي ان أن او أو لا مع".split())


# --- Semaine 5 : « arabe léger ». Mesuré en semaine 4 : le BM25 ne progresse pas en arabe. Deux causes constatées sur le corpus
# (docs/preuves/retrieval_s05.md) : (1) les clitiques collés au mot (« للمستخدم » = لـ + ال + مستخدم) que « ال » seul ne retire pas ;
# (2) le vocabulaire courant diffère de celui de la loi (« فترة التجربة » / la loi dit « مدة تجريبية »).
_AR_DIAC = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال")
_AR_SUFFIXES = ("ها", "ان", "ات", "ون", "ين", "يه", "ه", "ي")


def _is_arabic(w: str) -> bool:
    return any("\u0600" <= c <= "\u06ff" for c in w)


def ar_light_stem(w: str) -> str:
    """Racinisation légère (famille Larkey) : retire un préfixe collé (وال، بال، كال، فال، لل، ال, puis و ب ل ف ك seul) et un suffixe
    courant, en gardant au moins 3 lettres. N'altère pas les mots latins."""
    w = _AR_DIAC.sub("", w)
    for pre in _AR_PREFIXES:
        if w.startswith(pre) and len(w) - len(pre) >= 3:
            w = w[len(pre):]
            break
    else:
        if len(w) > 4 and w[0] in "وبلفك":
            w = w[1:]
    for suf in _AR_SUFFIXES:
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    return w


# Lexique arabe (formes NORMALISÉES : ة -> ه, أ -> ا). Chaque ligne vient d'un constat sur le texte de la loi 90-11, pas d'une question de test :
#   « تجريبيه » 3 articles, « تجربه » 0 ; « عزل » art. 73, « تسريح » 5 articles ; « عطله » 17 articles, « اجازه » 0.
SYNONYMS_AR = [
    (r"تجربه", "تجريبيه"),
    (r"تسريح|طرد|فصل من العمل", "عزل تسريح"),
    (r"اجازه|اجازات", "عطله"),
]


def tokenize(text: str, stem: int = 5, light: bool = False) -> list[str]:
    """stem=0 : découpage de la semaine 2 (accents, casse, mots vides) ; stem=5 : + « ال » retiré et racine de 5 lettres.
    light=True (semaine 5) : les mots ARABES passent par ar_light_stem au lieu de « ال + 5 lettres » ; les mots latins ne changent pas."""
    s = unicodedata.normalize("NFKD", text.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).translate(AR_NORM)
    words = [w for w in re.findall(r"\w+", s) if w not in STOP and len(w) > 1]
    if not stem:
        return words
    out = []
    for w in words:
        if light and _is_arabic(w):
            out.append(ar_light_stem(w))
            continue
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        out.append(w[:stem])
    return out


def expand_query(question: str, light: bool = False) -> str:
    """Ajoute à la question les formes longues des abréviations (CDD...) et le vocabulaire de la loi (light : + lexique arabe, semaine 5)."""
    extra: list[str] = []
    low = question.lower()
    if light:
        norm = low.translate(AR_NORM)
        extra += [add for pattern, add in SYNONYMS_AR if re.search(pattern, norm)]
    for abbr, long in ABBREVIATIONS.items():
        if re.search(rf"\b{abbr}\b", low):
            extra.append(long)
    for pattern, add in SYNONYMS:
        if re.search(pattern, low):
            extra.append(add)
    return question if not extra else question + " " + " ".join(extra)


@dataclass
class Hit:
    ref: str
    no: str | None
    lang: str
    content: str
    url: str = ""
    date: str = ""
    score: float = 0.0                   # score de fusion (RRF)
    dense: float | None = None           # meilleur cosinus E5 parmi les passages de cet article
    bm25: float = 0.0                    # meilleur score BM25
    rank: int = 0
    circulaire: bool = False
    alts: dict[str, str] = field(default_factory=dict)   # langue -> contenu (FR et AR du même article)


class Retriever:
    def __init__(self, passages: list[dict], vectors: np.ndarray | None = None,
                 encode: Callable[[list[str]], np.ndarray] | None = None):
        self.passages = passages
        self.vectors = vectors
        self.encode = encode
        self.stem = 5
        self.light = False                       # semaine 5 : True = arabe léger + lexique arabe (défaut inchangé : preuves de la semaine 4 rejouables)
        self._bm25: dict[tuple[int, bool], BM25Okapi] = {}
        self._by_key: dict[tuple, list[int]] = {}
        for i, p in enumerate(passages):
            self._by_key.setdefault((p["text_ref"], canon_no(p.get("article_no")), p["lang"]), []).append(i)
        self.dense_error: str | None = None if (vectors is not None and encode is not None) else "dense désactivé"

    def _bm25_for(self, stem: int, light: bool = False) -> BM25Okapi:
        if (stem, light) not in self._bm25:
            self._bm25[(stem, light)] = BM25Okapi([tokenize(p["content"], stem, light) for p in self.passages])
        return self._bm25[(stem, light)]

    @classmethod
    def from_cfg(cls, cfg: dict, model_name: str = DEFAULT_MODEL, use_dense: bool = True) -> "Retriever":
        d = cfg["paths"]["data_dir"] / "index"
        passages = [json.loads(l) for l in open(d / "passages.jsonl", encoding="utf-8")]
        vectors = encode = None
        err = None if use_dense else "dense désactivé (BM25 seul)"
        vec_path = d / f"{model_name.split('/')[-1]}.npy"
        if use_dense:
            try:
                os.environ.setdefault("OMP_NUM_THREADS", "1")          # macOS : évite le conflit torch / OpenMP
                os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
                from sentence_transformers import SentenceTransformer
                vectors = np.load(vec_path)
                if len(vectors) != len(passages):
                    raise ValueError(f"{vec_path.name} : {len(vectors)} vecteurs pour {len(passages)} passages (relancer build_index.py)")
                model = SentenceTransformer(model_name)
                encode = lambda texts: model.encode(texts, normalize_embeddings=True).astype("float32")
            except Exception as e:  # noqa: BLE001 : on continue en BM25 seul et on le dit
                vectors = encode = None
                err = f"dense indisponible ({type(e).__name__}: {e}) : BM25 seul"
        r = cls(passages, vectors, encode)
        r.light = bool((cfg.get("rag") or {}).get("arabic_light", False))     # semaine 5 : à passer à true si V8 >= V6 (docs/preuves/retrieval_s05.md)
        r.dense_error = err if not (vectors is not None and encode is not None) else None
        return r

    # ------------------------------------------------------------------ recherche
    def search(self, question: str, k: int = 5, restrict_ref: str | None = None, expand: bool = True,
               pool: int = 40, mode: str = "hybrid", stem: int | None = None, light: bool | None = None) -> list[Hit]:
        """mode : « hybrid » (BM25 + E5 si disponible), « bm25 » ou « dense ». stem : racine BM25 (0 = semaine 2, 5 = défaut).
        light : arabe léger + lexique arabe (semaine 5) ; None = valeur de self.light."""
        if mode not in ("hybrid", "bm25", "dense"):
            raise ValueError(f"mode inconnu : {mode}")
        stem = self.stem if stem is None else stem
        light = self.light if light is None else light
        q = expand_query(question, light) if expand else question
        has_dense = self.vectors is not None and self.encode is not None
        if mode == "dense" and not has_dense:
            raise RuntimeError("mode « dense » demandé mais le modèle d'embeddings n'est pas chargé")
        bm = np.array(self._bm25_for(stem, light).get_scores(tokenize(q, stem, light)), dtype=float) if mode != "dense" else np.zeros(len(self.passages))
        dense = None
        if has_dense and mode != "bm25":
            qv = self.encode(["query: " + question])[0]
            dense = self.vectors @ qv
        if restrict_ref:
            mask = np.array([p["text_ref"] != restrict_ref for p in self.passages])
            bm = np.where(mask, -1e9, bm)
            if dense is not None:
                dense = np.where(mask, -1e9, dense)
        fused: dict[int, float] = {}
        for scores in ((bm, dense) if mode != "dense" else (dense,)):
            if scores is None:
                continue
            for rank, i in enumerate(np.argsort(-scores)[:pool], 1):
                if scores[i] <= -1e8 or (scores is bm and scores[i] <= 0):
                    continue
                fused[i] = fused.get(i, 0.0) + 1.0 / (60 + rank)
        hits: dict[tuple, Hit] = {}
        for i, s in sorted(fused.items(), key=lambda kv: -kv[1]):
            p = self.passages[i]
            no = canon_no(p.get("article_no"))
            key = (p["text_ref"], no) if no else (p["text_ref"], None, p["pid"])
            h = hits.get(key)
            if h is None:
                h = hits[key] = Hit(ref=p["text_ref"], no=no, lang=p["lang"], content=p["content"], url=p.get("source_url", ""),
                                    date=p.get("date") or "", score=s, circulaire=bool(p.get("circulaire")))
            else:
                h.score += s
            h.alts.setdefault(p["lang"], p["content"])
            h.bm25 = max(h.bm25, float(bm[i]))
            if dense is not None:
                h.dense = max(h.dense if h.dense is not None else -1.0, float(dense[i]))
        out = sorted(hits.values(), key=lambda h: -h.score)[:k]
        for rank, h in enumerate(out, 1):
            h.rank = rank
        return out

    # ------------------------------------------------------------------ accès direct à un article de l'index
    def get_passage(self, ref: str, no: str, lang: str = "fr") -> tuple[str, str] | None:
        """(contenu, url) du passage (texte, article) : sert à lire la règle qui REMPLACE un article abrogé."""
        for l in dict.fromkeys([lang, "fr", "ar"]):
            idx = self._by_key.get((ref, canon_no(no), l))
            if idx:
                p = self.passages[idx[0]]
                return p["content"], p.get("source_url", "")
        return None
