"""Tests semaine 4 : jeu de test de 30 questions et correspondance des articles attendus.

Lancer : python -m pytest tests/test_week4_evalutil.py -q
"""
from collections import Counter
from pathlib import Path

from jurideazor.reasoning.evalutil import answer_keys, first_rank, forbidden_keys, key_matches, load_questions, retrieval_keys
from jurideazor.reasoning.retrieve import Hit

ROOT = Path(__file__).resolve().parents[1]


def test_the_test_set_meets_the_requirements():
    qs = load_questions(ROOT)
    assert len(qs) == 30
    assert Counter(q["langue"] for q in qs) == {"fr": 20, "ar": 10}
    assert sum(q["hors_perimetre"] == "oui" for q in qs) >= 5            # plusieurs questions hors corpus
    assert Counter(q["jeu"] for q in qs) == {"dev": 12, "test": 18}
    assert len({q["id"] for q in qs}) == 30


def test_in_scope_questions_have_expected_articles_and_out_of_scope_ones_do_not():
    for q in load_questions(ROOT):
        keys, _ = answer_keys(q)
        assert bool(keys) == (q["hors_perimetre"] != "oui"), q["id"]


def test_legacy_questions_keep_the_week1_format():
    q = [q for q in load_questions(ROOT) if q["id"] == "Q06"][0]
    keys, loose = answer_keys(q)
    assert loose and ("loi:90-11", "12") in keys


def test_new_questions_use_full_references():
    q = [q for q in load_questions(ROOT) if q["id"] == "Q09"][0]
    assert answer_keys(q) == ([("loi:90-11", "22")], False)
    assert ("ordonnance:97-03", "2") in retrieval_keys(q)[0] and forbidden_keys(q) == [("ordonnance:97-03", "2")]


def test_key_matching():
    assert key_matches("loi:90-11", "12 bis", ("loi:90-11", "12 bis"))
    assert not key_matches("loi:90-11", "12 bis", ("loi:90-11", "12"))
    assert key_matches("loi:90-11", "12 bis", ("loi:90-11", "12"), loose=True)         # format de la semaine 1 : numéro de base
    assert not key_matches("ordonnance:97-03", "2", ("loi:90-11", "2"), loose=True)
    assert key_matches(None, "22", ("loi:90-11", "22"))


def test_first_rank():
    hits = [Hit("loi:90-11", "5", "fr", ""), Hit("loi:90-11", "22", "fr", ""), Hit("ordonnance:97-03", "2", "fr", "")]
    assert first_rank(hits, [("loi:90-11", "22")]) == 2
    assert first_rank(hits, [("ordonnance:97-03", "2"), ("loi:90-11", "22")]) == 2
    assert first_rank(hits, [("loi:90-11", "99")]) is None
