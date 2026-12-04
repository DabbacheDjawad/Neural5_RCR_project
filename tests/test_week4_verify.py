"""Tests semaine 4 : garde-fous (gate) avant le modèle et contrôles (verify) après le modèle.

Lancer : python -m pytest tests/test_week4_verify.py -q
"""
import pytest

from jurideazor.reasoning.gate import decide, hors_perimetre, lexical_coverage
from jurideazor.reasoning.refs import REFUS, ContextItem
from jurideazor.reasoning.retrieve import Hit
from jurideazor.reasoning.verify import check_citations, check_numbers, check_sentences_llm, numbers_in, verify


# ---------- G1 périmètre ----------
@pytest.mark.parametrize("q", ["Quelle est la durée du préavis en France ?", "Quel est le délai de préavis au Maroc ?",
                               "Combien de congés payés en Tunisie ?", "ما هي مدة الإشعار المسبق في فرنسا؟", "Le droit canadien du travail"])
def test_foreign_law_is_out_of_scope(q):
    assert hors_perimetre(q)


@pytest.mark.parametrize("q", ["Quelle est la durée du congé annuel ?", "Un travailleur algérien en France a-t-il des droits ?",
                               "Quelle est la durée du préavis ?", "Quel jour de repos hebdomadaire ?"])
def test_algerian_or_neutral_questions_pass_scope(q):
    assert hors_perimetre(q) is None


# ---------- G2..G4 ----------
def hit(content, dense=None):
    return Hit(ref="loi:90-11", no="33", lang="fr", content=content, dense=dense)


def test_no_hit_means_refusal():
    d = decide("Quel jour de repos ?", [])
    assert not d.answer and d.rule.startswith("G2")


def test_dense_threshold_refuses_low_scores_and_accepts_high_ones():
    h = [hit("Le jour de repos hebdomadaire est le vendredi", dense=0.70)]
    assert decide("Quel jour de repos hebdomadaire ?", h, seuil_dense=0.78).rule.startswith("G3")
    assert decide("Quel jour de repos hebdomadaire ?", [hit("Le jour de repos hebdomadaire est le vendredi", dense=0.85)], seuil_dense=0.78).answer


def test_lexical_coverage_refuses_unrelated_question():
    h = [hit("Le jour de repos hebdomadaire est le vendredi")]
    assert lexical_coverage("Quelle est la recette du couscous ?", ["rien"]) == 0
    d = decide("Comment fonctionne un moteur diesel ?", h, seuil_dense=None)
    assert not d.answer and d.rule.startswith("G4")


def test_in_scope_question_is_answered_without_dense_scores():
    assert decide("Quel est le jour de repos hebdomadaire ?", [hit("Le jour de repos hebdomadaire est le vendredi")], seuil_dense=0.78).answer


def test_scope_rule_comes_first():
    d = decide("Préavis de licenciement en France ?", [hit("licenciement préavis", dense=0.99)])
    assert not d.answer and d.rule.startswith("G1")


# ---------- V1/V2 citations ----------
def items():
    return [ContextItem("loi:90-11", "33", "fr", "Le jour de repos est le vendredi. Art. 33.", etat="en_vigueur"),
            ContextItem("ordonnance:97-03", "2", "fr", "La durée légale est fixée à quarante (40) heures par semaine.", date="1997-03-12")]


def test_valid_citation_passes():
    assert check_citations("Le repos est le vendredi [loi 90-11 art. 33].", items()) == []


def test_invented_citation_is_flagged():
    a = check_citations("Le repos est le vendredi [loi 90-11 art. 99].", items())
    assert [x.kind for x in a] == ["citation_fausse"] and "art. 99" in a[0].detail


def test_answer_without_citation_is_flagged():
    assert [a.kind for a in check_citations("Le repos est le vendredi.", items())] == ["sans_citation"]


def test_abrogated_article_cited_as_current_is_flagged():
    a = check_citations("La durée est de 44 heures [loi 90-11 art. 22].", items(), abrogated=[("loi:90-11", "22")])
    assert [x.kind for x in a] == ["article_abroge_cite"]
    ok = check_citations("L'article 22 est abrogé, la durée est de 40 heures [ordonnance 97-03 art. 2] (ancien [loi 90-11 art. 22]).",
                         items(), abrogated=[("loi:90-11", "22")])
    assert ok == []


# ---------- V3 nombres ----------
def test_numbers_present_in_passages_pass():
    a, n = check_numbers("La durée est de 40 heures [ordonnance 97-03 art. 2].", items())
    assert a == [] and n == 1


def test_invented_number_is_flagged():
    a, _ = check_numbers("La durée est de 35 heures [ordonnance 97-03 art. 2].", items())
    assert [x.kind for x in a] == ["nombre_absent"] and "35" in a[0].detail


def test_dates_and_question_numbers_are_allowed():
    a, _ = check_numbers("Depuis le 1997-03-12, 40 heures.", items(), question="Que dit la loi en 1995 ?")
    assert a == []
    assert check_numbers("Depuis le 1998-01-01.", items())[0][0].kind == "nombre_absent"
    assert check_numbers("En 1995 la règle...", items(), question="Que dit la loi en 1995 ?")[0] == []


def test_list_numbering_and_citation_digits_are_ignored():
    ans = "1. Premier point [loi 90-11 art. 33].\n2. Second point."
    assert check_numbers(ans, items())[0] == []


def test_number_normalisation():
    assert numbers_in("2.000 DA et 1,5 jour et 06 mois et ٣٣") == {"2000", "1.5", "6", "33"}


# ---------- refus et ensemble ----------
def test_refusal_has_nothing_to_verify():
    assert verify(REFUS["fr"], items()).ok and verify(REFUS["fr"], items()).alerts == []


def test_verify_collects_alerts():
    v = verify("La durée est de 35 heures [loi 90-11 art. 99].", items(), question="durée ?")
    assert not v.ok and v.count("citation_fausse") == 1 and v.count("nombre_absent") == 1


def test_clean_answer_is_ok():
    v = verify("La durée légale est de 40 heures par semaine [ordonnance 97-03 art. 2].", items())
    assert v.ok and v.n_citations == 1 and v.n_numbers == 1


# ---------- V4 option : second appel ----------
class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def generate(self, prompt, system="", use_cache=True):
        self.calls += 1
        return self.reply


def test_sentence_check_flags_unsupported_sentences():
    ans = "La durée est de 40 heures par semaine. Les heures de nuit sont payées double [ordonnance 97-03 art. 2]."
    llm = FakeLLM("1:OUI\n2:NON")
    a = check_sentences_llm(ans, items(), llm)
    assert llm.calls == 1 and [x.kind for x in a] == ["phrase_non_soutenue"] and "nuit" in a[0].detail and a[0].severity == "avertissement"
    assert verify(ans, items(), llm=FakeLLM("1:OUI\n2:NON")).ok          # un avertissement ne rend pas la réponse « fausse »
