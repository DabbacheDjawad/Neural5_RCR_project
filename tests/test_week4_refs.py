"""Tests semaine 4 : références et citations (conventions partagées)."""
from jurideazor.reasoning.refs import (ContextItem, canon_no, cite, is_refusal, label, parse_citations, prettify, REFUS)


def test_label_and_cite():
    assert label("loi:90-11", "12") == "loi 90-11 art. 12"
    assert label("decret_legislatif:94-03") == "décret législatif 94-03"
    assert cite("ordonnance:97-03", "2") == "[ordonnance 97-03 art. 2]"


def test_canon_no():
    assert canon_no("12bis") == "12 bis" and canon_no("73 - 4") == "73-4" and canon_no("1er") == "1"
    assert canon_no("٣٣") == "33" and canon_no("12 BIS") == "12 bis"


def test_parse_simple_citation():
    c = parse_citations("Le repos est le vendredi [loi 90-11 art. 33].")
    assert [(x.ref, x.no) for x in c] == [("loi:90-11", "33")]


def test_parse_several_articles_and_inheritance():
    c = parse_citations("CDD [loi 90-11 art. 12 et 12 bis] ; contrôle [art. 12 bis] ; amende [ordonnance 96-21 art. 146 bis]")
    assert [(x.ref, x.no) for x in c] == [("loi:90-11", "12"), ("loi:90-11", "12 bis"), ("loi:90-11", "12 bis"),
                                         ("ordonnance:96-21", "146 bis")]


def test_parse_semicolon_group_and_accents():
    c = parse_citations("[loi 90-11 art. 73-2 ; décret législatif 94-03 art. 87 bis]")
    assert [(x.ref, x.no) for x in c] == [("loi:90-11", "73-2"), ("decret_legislatif:94-03", "87 bis")]


def test_parse_arabic_digits_and_no_citation():
    assert parse_citations("[loi 90-11 art. ٣٣]")[0].no == "33"
    assert parse_citations("Aucune citation ici, 44 heures.") == []


def test_refusal_detection():
    assert is_refusal(REFUS["fr"]) and is_refusal(REFUS["ar"])
    assert is_refusal("Je ne trouve pas de règle dans le corpus.")
    assert not is_refusal("Le repos est le vendredi [loi 90-11 art. 33].")


def test_context_item_header():
    it = ContextItem("loi:90-11", "12", "fr", "x", date="1996-07-10", etat="en_vigueur")
    assert it.header() == "[loi 90-11 art. 12 | texte du 1996-07-10 | EN VIGUEUR]"
    assert it.key == ("loi:90-11", "12")


def test_prettify_trace_sentences():
    assert prettify("loi:90-11 art. 22 est abrogé par ordonnance:97-03 ; decret_executif:94-77") == \
        "loi 90-11 art. 22 est abrogé par ordonnance 97-03 ; décret exécutif 94-77"
    assert prettify("version 719 du 1990-04-21 (fr)") == "version 719 du 1990-04-21 (fr)"
