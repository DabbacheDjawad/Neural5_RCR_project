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


def tokenize(text: str, stem: int = 5) -> list[str]:
    """stem=0 : découpage de la semaine 2 (accents, casse, mots vides) ; stem=5 : + « ال » retiré et racine de 5 lettres."""
    s = unicodedata.normalize("NFKD", text.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).translate(AR_NORM)
    words = [w for w in re.findall(r"\w+", s) if w not in STOP and len(w) > 1]
    if not stem:
        return words
    out = []
    for w in words:
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]
        out.append(w[:stem])
    return out


def expand_query(question: str) -> str:
    """Ajoute à la question les formes longues des abréviations (CDD...) et le vocabulaire de la loi."""
    extra: list[str] = []
    low = question.lower()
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
        self._bm25: dict[int, BM25Okapi] = {}
        self._by_key: dict[tuple, list[int]] = {}
        for i, p in enumerate(passages):
            self._by_key.setdefault((p["text_ref"], canon_no(p.get("article_no")), p["lang"]), []).append(i)
        self.dense_error: str | None = None if (vectors is not None and encode is not None) else "dense désactivé"

    def _bm25_for(self, stem: int) -> BM25Okapi:
        if stem not in self._bm25:
            self._bm25[stem] = BM25Okapi([tokenize(p["content"], stem) for p in self.passages])
        return self._bm25[stem]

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
        r.dense_error = err if not (vectors is not None and encode is not None) else None
        return r

    # ------------------------------------------------------------------ recherche
    def search(self, question: str, k: int = 5, restrict_ref: str | None = None, expand: bool = True,
               pool: int = 40, mode: str = "hybrid", stem: int | None = None) -> list[Hit]:
        """mode : « hybrid » (BM25 + E5 si disponible), « bm25 » ou « dense ». stem : racine BM25 (0 = semaine 2, 5 = défaut)."""
        if mode not in ("hybrid", "bm25", "dense"):
            raise ValueError(f"mode inconnu : {mode}")
        stem = self.stem if stem is None else stem
        q = expand_query(question) if expand else question
        has_dense = self.vectors is not None and self.encode is not None
        if mode == "dense" and not has_dense:
            raise RuntimeError("mode « dense » demandé mais le modèle d'embeddings n'est pas chargé")
        bm = np.array(self._bm25_for(stem).get_scores(tokenize(q, stem)), dtype=float) if mode != "dense" else np.zeros(len(self.passages))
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
