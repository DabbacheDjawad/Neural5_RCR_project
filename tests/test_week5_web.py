"""Semaine 5 : fiches sources (texte exact FR/AR, JO, citations) et interface web (client de test Flask, faux modèle)."""
import sqlite3

import pytest

from jurideazor.reasoning.rag import RagPipeline
from jurideazor.reasoning.retrieve import Retriever
from jurideazor.reasoning.sources import build_sources, citation_report, link_citations
from jurideazor.web.app import MAX_PER_MIN, StubLLM, create_app
from jurideazor.web.payload import answer_payload
from week5_fixtures import FakeLLM, PASSAGES, TODAY, make_kb


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    return make_kb(tmp_path_factory.mktemp("kb"))


def answer(kb, reply, q, tools="plan"):
    p = RagPipeline(Retriever(PASSAGES), FakeLLM(reply), kb, "regles", seuil_dense=None, today=TODAY, tools=tools)
    return p, p.answer(q)


def test_cards_give_both_editions_version_and_official_journal(kb):
    p, a = answer(kb, "La période d'essai est de dix (10) mois en FR et six (06) mois en AR [loi 90-11 art. 18].", "Quelle est la durée maximale de la période d'essai ?")
    cards = build_sources(a, kb.conn)
    c18 = next(c for c in cards if c.no == "18")
    assert set(c18.texts) == {"fr", "ar"} and "dix (10) mois" in c18.texts["fr"] and c18.cited
    assert "divergence_fr_ar" in c18.flags and c18.etat == "en_vigueur"
    assert c18.jo.get("url", "").startswith("http") and "JO" in c18.jo["label"]
    kb.conn.execute("UPDATE texts SET page_start = 2, page_end = 15 WHERE id = 1")                      # la plage de pages sert à ouvrir le PDF au bon endroit
    c = next(c for c in build_sources(a, kb.conn) if c.no == "18")
    assert c.jo["url_page"].endswith("#page=2") and "pages PDF 2-15" in c.jo["label"]


def test_a_citation_without_a_card_is_reported_unfounded(kb):
    p, a = answer(kb, "Le repos est le vendredi [loi 90-11 art. 33] et la durée est de 48 heures [loi 90-11 art. 99].", "Quel est le jour de repos hebdomadaire ?", tools="off")
    cards = build_sources(a, kb.conn)
    rep = citation_report(a, cards)
    assert [r["statut"] for r in rep] == ["fondée", "non fondée"]
    html = link_citations(a.text, cards)
    assert 'href="#src-1"' in html and 'class="cite bad"' in html


def test_model_output_is_escaped_in_the_answer_html(kb):
    cards = build_sources(answer(kb, "x", "Quel est le jour de repos hebdomadaire ?", tools="off")[1], kb.conn)
    html = link_citations("<script>alert(1)</script> [loi 90-11 art. 33]", cards)
    assert "<script>" not in html and "&lt;script&gt;" in html


class FakeFactory:
    def __init__(self, kb, reply):
        self.kb, self.llm, self.retriever, self.conn = kb, FakeLLM(reply), Retriever(PASSAGES), kb.conn

    def pipeline(self, mode, tools):
        return RagPipeline(self.retriever, self.llm, self.kb if mode == "regles" else None, mode, seuil_dense=None, today=TODAY,
                           tools=tools if mode == "regles" else "off")


@pytest.fixture()
def client(kb):
    return create_app(FakeFactory(kb, "La durée légale était de 44 heures [loi 90-11 art. 22].")).test_client()


def test_page_and_health(client):
    page = client.get("/").get_data(as_text=True)
    assert "Jurideazor" in page and "textContent" not in page.split("<script>")[0] and "__EXAMPLES__" not in page
    assert client.get("/api/health").get_json()["ok"] is True


def test_ask_returns_answer_sources_explanation(client):
    j = client.post("/api/ask", json={"question": "Quelle était la durée légale hebdomadaire du travail en 1995 ?"}).get_json()
    assert not j["refused"] and j["confidence"]["level"] in ("élevée", "moyenne") and j["confidence"]["reasons"]
    assert any(s["no"] == "22" and s["cited"] and s["etat"] == "en_vigueur" for s in j["sources"])
    assert any(r["rule"] == "R5" and r["preuve"] for r in j["rules"]) and j["trajectory"][0] == "question"
    assert j["unfounded_citations"] == [] and 'class="cite"' in j["answer_html"]


def test_refusal_is_explained_not_hidden(client):
    j = client.post("/api/ask", json={"question": "Quelle est la durée du préavis en France ?"}).get_json()
    assert j["refused"] and j["confidence"]["level"] == "refus" and j["refusal"]["rule"]


@pytest.mark.parametrize("body", [{"question": "a"}, {"question": "ok ok ok", "mode": "pirate"}, {"question": "ok ok ok", "date": "demain"}, {}])
def test_bad_requests_are_rejected(client, body):
    assert client.post("/api/ask", json=body).status_code == 400


def test_rate_limit_protects_the_model_quota(client):
    codes = [client.post("/api/ask", json={"question": "Quel est le jour de repos hebdomadaire ?", "tools": "off"}).status_code for _ in range(MAX_PER_MIN + 2)]
    assert codes[:MAX_PER_MIN] == [200] * MAX_PER_MIN and codes[MAX_PER_MIN:] == [429, 429]


def test_stub_llm_never_calls_a_service_and_cites_the_first_article():
    out = StubLLM().generate("Question : ...\n[loi 90-11 art. 33 | texte du 1990-04-21 | EN VIGUEUR]\nArt. 33. — Le jour de repos hebdomadaire est fixé au vendredi. Autre phrase.")
    assert out.endswith("[loi 90-11 art. 33]") and "vendredi" in out
