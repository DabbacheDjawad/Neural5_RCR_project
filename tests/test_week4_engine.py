"""Tests semaine 4 : moteur de règles (unification, chaînage avant, négation, trace, « et si ? »).

Lancer : python -m pytest tests/test_week4_engine.py -q
Cas d'école du cours (règlement de passage) en miniature, puis cas juridique (versions datées).
"""
import pytest

from jurideazor.reasoning.engine import Engine, Not, Rule, unify


# ---------- unification ----------
def test_unify_binds_variables():
    assert unify(("note", "?E", "maths", "?V"), ("note", "amine", "maths", 7.5)) == {"?E": "amine", "?V": 7.5}


def test_unify_rejects_different_constant_or_arity():
    assert unify(("note", "?E", "maths", "?V"), ("note", "amine", "algo", 7.5)) is None
    assert unify(("note", "?E"), ("note", "amine", "algo")) is None


def test_unify_same_variable_must_have_same_value():
    assert unify(("egal", "?X", "?X"), ("egal", "a", "a")) == {"?X": "a"}
    assert unify(("egal", "?X", "?X"), ("egal", "a", "b")) is None


def test_anonymous_variable_never_binds():
    assert unify(("p", "?_", "?_"), ("p", 1, 2)) == {}


# ---------- chaînage avant (mini règlement : A2, A3, A4, A8) ----------
def reglement():
    return [
        Rule("A2", ("module_acquis", "?E", "?M"), [("note", "?E", "?M", "?V"), ("seuil", "module", "?S"), (">=", "?V", "?S")],
             "{E} a au moins {S} en {M}"),
        Rule("A3", ("semestre_acquis", "?E", "?Sem"), [("moy_sem", "?E", "?Sem", "?Moy"), ("seuil", "compensation", "?S"), (">=", "?Moy", "?S")]),
        Rule("A4", ("module_compense", "?E", "?M"),
             [("note", "?E", "?M", "?V"), ("module_de", "?M", "?Sem"), ("semestre_acquis", "?E", "?Sem"), ("<", "?V", 10)]),
    ]


FAITS = [("note", "amine", "maths", 7.5), ("note", "amine", "algo", 12), ("module_de", "maths", "S1"),
         ("module_de", "algo", "S1"), ("moy_sem", "amine", "S1", 10.25), ("seuil", "compensation", 10),
         ("seuil", "module", 10)]


def test_forward_chaining_reaches_saturation_with_chained_rules():
    kb = Engine(reglement()).run(FAITS)
    assert kb.holds(("module_acquis", "amine", "algo"))
    assert not kb.holds(("module_acquis", "amine", "maths"))
    assert kb.holds(("semestre_acquis", "amine", "S1"))
    assert kb.holds(("module_compense", "amine", "maths"))      # A4 s'appuie sur la conclusion de A3


def test_one_rule_applies_to_every_student():
    faits = FAITS + [("note", "lina", "algo", 15)]
    kb = Engine(reglement()).run(faits)
    assert {b["?E"] for b in kb.query(("module_acquis", "?E", "algo"))} == {"amine", "lina"}


def test_explain_gives_rule_and_premises():
    kb = Engine(reglement()).run(FAITS)
    text = "\n".join(kb.explain(("module_compense", "amine", "maths")))
    assert "A4" in text and "semestre_acquis(amine, S1)" in text and "A3" in text
    assert "[fait]" in text and "moy_sem(amine, S1, 10.25)" in text


def test_what_if_changes_one_parameter():
    kb = Engine(reglement()).run(FAITS)
    r = kb.what_if(remove=[("seuil", "compensation", 10)], add=[("seuil", "compensation", 10.5)])
    assert ("semestre_acquis", "amine", "S1") in r.lost       # 10,25 < 10,5
    assert ("module_compense", "amine", "maths") in r.lost
    assert ("module_acquis", "amine", "algo") not in r.lost


# ---------- négation et strates ----------
def test_negation_as_failure_with_strata():
    rules = [
        Rule("existe", ("existe", "?A"), [("version", "?A", "?De"), ("date_ref", "?D"), ("<=", "?De", "?D")], stratum=0),
        Rule("inexistant", ("inexistant", "?A"), [("article", "?A"), Not(("existe", "?A"))], stratum=1),
    ]
    faits = [("article", "87 bis"), ("version", "87 bis", "1994-04-13"), ("date_ref", "1993-01-01")]
    kb = Engine(rules).run(faits)
    assert kb.holds(("inexistant", "87 bis"))
    kb2 = kb.what_if(remove=[("date_ref", "1993-01-01")], add=[("date_ref", "2000-01-01")]).after
    assert not kb2.holds(("inexistant", "87 bis")) and kb2.holds(("existe", "87 bis"))


def test_negation_on_same_stratum_is_rejected():
    rules = [Rule("a", ("p", "?X"), [("q", "?X"), Not(("p", "?X"))], stratum=0)]
    with pytest.raises(ValueError):
        Engine(rules)


def test_unbound_head_variable_is_rejected():
    with pytest.raises(ValueError):
        Engine([Rule("mauvaise", ("p", "?X", "?Y"), [("q", "?X")])])


def test_unbound_test_variable_is_rejected():
    with pytest.raises(ValueError):
        Engine([Rule("mauvaise", ("p", "?X"), [("q", "?X"), ("<", "?Z", 3)])])


def test_external_predicate():
    eng = Engine([Rule("pair", ("pair", "?X"), [("n", "?X"), ("est_pair", "?X")])], builtins={"est_pair": lambda x: x % 2 == 0})
    kb = eng.run([("n", 1), ("n", 2), ("n", 4)])
    assert {f[1] for f in kb.facts_of("pair")} == {2, 4}


def test_looping_rules_are_stopped():
    rules = [Rule("boucle", ("n", "?Y"), [("n", "?X"), ("succ", "?X", "?Y")])]
    faits = [("n", 0)] + [("succ", i, i + 1) for i in range(500)]
    with pytest.raises(RuntimeError):
        Engine(rules).run(faits, max_rounds=20)


# ---------- cas juridique : version en vigueur à une date ----------
def test_legal_version_at_date_and_abrogation():
    rules = [
        Rule("R1", ("applicable", "?V", "?R", "?N"),
             [("version", "?V", "?R", "?N", "?De", "?A"), ("date_ref", "?D"), ("<=", "?De", "?D"), ("<", "?D", "?A")],
             "au {D}, la version {V} de l'article {N} est en vigueur"),
    ]
    faits = [("version", 1, "loi:90-11", "22", "1990-04-21", "1997-03-12"),
             ("version", 2, "loi:90-11", "12", "1990-04-21", "1996-07-10"),
             ("version", 3, "loi:90-11", "12", "1996-07-10", "9999-12-31"), ("date_ref", "1993-01-01")]
    kb = Engine(rules).run(faits)
    assert {f[1] for f in kb.facts_of("applicable")} == {1, 2}
    kb2 = kb.what_if(remove=[("date_ref", "1993-01-01")], add=[("date_ref", "2026-11-28")]).after
    assert {f[1] for f in kb2.facts_of("applicable")} == {3}   # 22 abrogé : plus de version applicable
