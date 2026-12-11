"""Semaine 5 : explicabilité (parcours, règles avec preuve, confiance motivée, trajectoire)."""
from jurideazor.reasoning.conflicts import Conflict
from jurideazor.reasoning.explain import compute_confidence, explain, parse_trace_line, render_markdown, render_text, trajectory
from week5_fixtures import make_kb, make_pipeline
import pytest


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    return make_kb(tmp_path_factory.mktemp("kb"))


Q95 = "Quelle était la durée légale hebdomadaire du travail en 1995 ?"
OK = "La durée légale était de quarante quatre heures, soit 44 heures [loi 90-11 art. 22]. Cette règle sera abrogée le 12 mars 1997."


def test_parse_trace_line():
    r = parse_trace_line("R5 abrogation ultérieure : loi 90-11 art. 22 sera abrogé")
    assert r == {"rule": "R5", "name": "abrogation ultérieure", "text": "loi 90-11 art. 22 sera abrogé"}


def test_explanation_lists_steps_rules_and_proofs(kb):
    p, _ = make_pipeline(kb, reply=OK)
    a = p.answer(Q95)
    e = explain(a)
    ids = [s.id for s in e.steps]
    assert ids[:3] == ["question", "recherche", "garde_fous"] and "regles" in ids and ids[-2:] == ["modele", "verification"]
    assert {"R4", "R5", "R6", "R16"} <= {r["rule"] for r in e.rules}
    assert all(r["preuve"] for r in e.rules)                                   # chaque règle porte son arbre de déduction
    assert e.trajectory[0] == "question" and "regles:R5" in e.trajectory and e.trajectory[-1] == "verification"
    assert next(s for s in e.steps if s.id == "question").status == "info"     # « année seule » : date approximée, dite
    txt = render_text(e, with_proofs=True)
    assert "PARCOURS" in txt and "Preuve R5" in txt and "TRAJECTOIRE" in txt
    assert "| Étape |" in render_markdown(e)


def test_confidence_is_never_given_without_reasons(kb):
    p, _ = make_pipeline(kb, reply="La durée légale est de 44 heures [loi 90-11 art. 22].")
    a = p.answer("Quelle était la durée légale hebdomadaire du travail le 15 mars 1995 ?")
    c = compute_confidence(a)
    assert c.level in ("élevée", "moyenne") and c.reasons


def test_refusal_has_its_own_level_and_a_short_trajectory(kb):
    p, llm = make_pipeline(kb)
    a = p.answer("Quelle est la durée du préavis en France ?")
    e = explain(a)
    assert a.refused and e.confidence.level == "refus" and not llm.calls
    assert e.trajectory[-1].startswith("refus:") and "modele" not in e.trajectory


def test_verification_error_drops_confidence_to_faible(kb):
    p, _ = make_pipeline(kb, reply="La durée est de 48 heures [loi 90-11 art. 99].")
    a = p.answer(Q95)
    assert explain(a).confidence.level == "faible"
    assert any("vérification" in r for r in explain(a).confidence.reasons)


def test_divergence_fr_ar_lowers_confidence_and_says_why(kb):
    p, llm = make_pipeline(kb, reply="La période d'essai est de dix (10) mois en FR et six (06) mois en AR [loi 90-11 art. 18].")
    a = p.answer("Quelle est la durée maximale de la période d'essai ?")
    assert any("divergence_fr_ar" in it.flags for it in a.items)
    c = explain(a).confidence
    assert c.level == "moyenne" and any("éditions FR et AR" in r for r in c.reasons)
    sent = llm.calls[-1][1]
    assert "six (06)" in sent or "ستة" in sent                                 # le texte de l'autre édition est bien donné au modèle


def test_unresolved_conflict_lowers_confidence(kb):
    p, _ = make_pipeline(kb, reply="La durée légale est de 44 heures [loi 90-11 art. 22].")
    a = p.answer("Quelle est la durée légale hebdomadaire du travail le 15 mars 1995 ?")
    a.conflicts = [Conflict("valeurs", [("loi:90-11", "22")], "44 / 40", "aucune règle ne tranche", penalty=1)]
    assert explain(a).confidence.level == "moyenne"
    assert any(t.startswith("conflit:valeurs:non_resolu") for t in trajectory(a))
