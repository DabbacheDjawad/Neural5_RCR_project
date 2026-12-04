"""Tests semaine 4 : recherche hybride BM25 + dense, expansion des abréviations.

Lancer : python -m pytest tests/test_week4_retrieve.py -q
Le modèle E5 n'est pas chargé : un « encodeur » de test (sacs de mots) joue le rôle du modèle.
Les tests « index réel » (fin du fichier) utilisent data/index/ et sont ignorés s'il est absent.
"""
import json
from pathlib import Path

import numpy as np
import pytest

from jurideazor.reasoning.retrieve import Retriever, expand_query, tokenize

ROOT = Path(__file__).resolve().parents[1]

PASSAGES = [
    {"pid": "a", "text_ref": "loi:90-11", "lang": "fr", "article_no": "33", "content": "Art. 33. — Le jour normal de repos hebdomadaire est fixé au vendredi.", "source_url": "u1", "date": "1990-04-21"},
    {"pid": "b", "text_ref": "loi:90-11", "lang": "ar", "article_no": "33", "content": "المادة 33 : يوم الراحة الأسبوعية هو يوم الجمعة", "source_url": "u1b", "date": "1990-04-21"},
    {"pid": "c", "text_ref": "loi:90-11", "lang": "fr", "article_no": "12", "content": "Art. 12. — Le contrat de travail peut être conclu pour une durée déterminée dans les cas prévus.", "source_url": "u2", "date": "1990-04-21"},
    {"pid": "d", "text_ref": "loi:90-11", "lang": "fr", "article_no": "73", "content": "Art. 73. — Le licenciement intervient dans le cas de fautes graves.", "source_url": "u3", "date": "1990-04-21"},
    {"pid": "e", "text_ref": "ordonnance:97-03", "lang": "fr", "article_no": "2", "content": "Art. 2. — La durée légale hebdomadaire du travail est fixée à quarante (40) heures.", "source_url": "u4", "date": "1997-01-11"},
    {"pid": "f", "text_ref": "ordonnance:97-02", "lang": "fr", "article_no": None, "content": "Visas et préambule de l'ordonnance sans article identifié sur les caisses de congé.", "source_url": "u5", "date": "1997-01-11"},
]
VOCAB = sorted({w for p in PASSAGES for w in tokenize(p["content"])} | {"repos", "cdd", "determin"})


def bag(texts):
    out = []
    for t in texts:
        toks = tokenize(t.replace("query: ", ""))
        v = np.array([toks.count(w) for w in VOCAB], dtype="float32")
        n = np.linalg.norm(v)
        out.append(v / n if n else v)
    return np.array(out)


@pytest.fixture()
def hybrid():
    return Retriever(PASSAGES, bag([p["content"] for p in PASSAGES]), bag)


def test_tokenize_folds_accents_stems_and_drops_stopwords():
    assert tokenize("Le licenciement abusif") == ["licen", "abusi"]
    assert tokenize("الراحة") == tokenize("راحة")                 # article « ال » retiré
    assert tokenize("الأسبوعية") == tokenize("الاسبوعية")           # hamza normalisée
    assert "le" not in tokenize("le jour")


def test_expand_abbreviations_and_synonyms():
    assert "durée déterminée" in expand_query("Un CDD peut-il être renouvelé ?")
    assert "durée indéterminée" in expand_query("Quand un CDI commence-t-il ?")
    assert "licenciement" in expand_query("Mon patron m'a viré")
    assert expand_query("Quel est le jour de repos ?") == "Quel est le jour de repos ?"


def test_bm25_only_finds_the_article():
    r = Retriever(PASSAGES)
    assert r.dense_error is not None
    h = r.search("Quel est le jour de repos hebdomadaire ?", k=3)
    assert (h[0].ref, h[0].no) == ("loi:90-11", "33") and h[0].dense is None and h[0].bm25 > 0


def test_cdd_is_found_thanks_to_expansion():
    r = Retriever(PASSAGES)
    assert r.search("CDD", k=1, expand=False) == []
    assert r.search("CDD", k=1)[0].no == "12"


def test_hybrid_keeps_raw_scores_and_merges_languages(hybrid):
    h = hybrid.search("repos hebdomadaire vendredi", k=3)[0]
    assert h.no == "33" and h.dense is not None and 0 < h.dense <= 1.0
    assert set(h.alts) == {"fr", "ar"}          # FR et AR du même article réunis dans un seul résultat
    assert h.rank == 1


def test_arabic_question_retrieves_arabic_article(hybrid):
    assert hybrid.search("ما هو يوم الراحة الأسبوعية", k=1)[0].no == "33"


def test_restrict_to_one_text(hybrid):
    hits = hybrid.search("durée du travail contrat licenciement", k=5, restrict_ref="ordonnance:97-03")
    assert {h.ref for h in hits} == {"ordonnance:97-03"}


def test_text_without_article_number_is_kept_as_its_own_hit(hybrid):
    h = hybrid.search("caisses de congé préambule", k=2)[0]
    assert h.ref == "ordonnance:97-02" and h.no is None


def test_get_passage_with_language_fallback():
    r = Retriever(PASSAGES)
    assert r.get_passage("ordonnance:97-03", "2", "ar")[0].startswith("Art. 2.")
    assert r.get_passage("loi:90-11", "33", "ar")[1] == "u1b"
    assert r.get_passage("loi:90-11", "999") is None


def test_search_modes_and_stem_variants(hybrid):
    q = "repos hebdomadaire vendredi"
    assert hybrid.search(q, k=1, mode="bm25")[0].dense is None
    assert hybrid.search(q, k=1, mode="dense")[0].no == "33" and hybrid.search(q, k=1, mode="dense")[0].bm25 == 0
    assert hybrid.search(q, k=1, mode="hybrid")[0].dense is not None
    # stem=0 : découpage de la semaine 2 -> « licenciements » ne retrouve pas « licenciement » ; stem=5 oui
    r = Retriever(PASSAGES)
    assert r.search("licenciements", k=1, mode="bm25", stem=0, expand=False) == []
    assert r.search("licenciements", k=1, mode="bm25", stem=5, expand=False)[0].no == "73"
    with pytest.raises(RuntimeError):
        r.search(q, mode="dense")
    with pytest.raises(ValueError):
        r.search(q, mode="autre")


def test_tokenize_stem_zero_is_the_week2_behaviour():
    assert tokenize("Le licenciement abusif", stem=0) == ["licenciement", "abusif"]
    assert tokenize("الراحة", stem=0) == ["الراحه"]          # ة -> ه (normalisation de la semaine 2), « ال » conservé


# ---------- index réel ----------
@pytest.fixture(scope="module")
def real():
    p = ROOT / "data" / "index" / "passages.jsonl"
    if not p.exists():
        pytest.skip("index absent")
    return Retriever([json.loads(l) for l in open(p, encoding="utf-8")])


def test_real_index_repos_hebdomadaire(real):
    assert any(h.ref == "loi:90-11" and h.no == "33" for h in real.search("Quel est le jour de repos hebdomadaire légal ?", k=3))


def test_real_index_replacement_passage_exists(real):
    content, url = real.get_passage("ordonnance:97-03", "2", "fr")
    assert "quarante (40) heures" in content and url.endswith("F1997003.pdf")


def test_real_index_dense_vectors_match_passages():
    v = ROOT / "data" / "index" / "multilingual-e5-small.npy"
    p = ROOT / "data" / "index" / "passages.jsonl"
    if not (v.exists() and p.exists()):
        pytest.skip("index absent")
    n = sum(1 for _ in open(p, encoding="utf-8"))
    assert np.load(v).shape[0] == n
