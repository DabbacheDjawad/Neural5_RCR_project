"""Semaine 5 : outils réels (calculs sourcés, planificateur, function calling avec faux modèle)."""
import json

import pytest

from jurideazor.reasoning.retrieve import Retriever
from jurideazor.reasoning.tools import MAX_CALLS, ToolBox, run_native, tool_notes
from week5_fixtures import PASSAGES, make_kb, make_pipeline


@pytest.fixture(scope="module")
def box(tmp_path_factory):
    kb = make_kb(tmp_path_factory.mktemp("kb"))
    return ToolBox(kb, Retriever(PASSAGES))


def test_anciennete_calendar_arithmetic(box):
    r = box.call("anciennete", {"date_debut": "2023-08-15", "date_fin": "2026-12-07"})
    assert r.ok and (r.value["annees"], r.value["mois"], r.value["jours"]) == (3, 3, 22) and r.value["total_mois"] == 39
    assert box.call("anciennete", {"date_debut": "2024-01-31", "date_fin": "2024-03-01"}).value["total_mois"] == 1   # fin de mois : pas de mois fantôme
    bad = box.call("anciennete", {"date_debut": "2026-01-02", "date_fin": "2025-01-01"})
    assert not bad.ok and "précède" in bad.error
    assert not box.call("anciennete", {"date_debut": "hier"}).ok


def test_duree_legale_is_read_from_the_article_in_force_at_the_date(box):
    r95 = box.call("duree_legale", {"date": "1995-06-01"})
    assert r95.ok and r95.value["heures_par_semaine"] == 44 and "art. 22" in r95.text
    r26 = box.call("duree_legale", {"date": "2026-01-01"})                      # art. 22 abrogé en 1997 : on lit l'ordonnance 97-03 art. 2
    assert r26.ok and r26.value["heures_par_semaine"] == 40 and "97-03" in r26.text and "abrogé" in r26.text
    assert r26.sources[0]["ref"] == "ordonnance:97-03"                          # la source est jointe, donc citable


def test_overtime_cap_combines_two_sourced_values(box):
    r = box.call("heures_supplementaires_max", {"date": "2026-01-01"})
    assert r.ok and r.value == {"pourcentage": 20, "duree_legale": 40, "heures_max_par_semaine": 8}
    r95 = box.call("heures_supplementaires_max", {"date": "1995-01-01"})
    assert r95.value["heures_max_par_semaine"] == 8.8
    assert {s["no"] for s in r95.sources} == {"22", "31"}


def test_annual_leave_uses_rate_and_cap_read_in_article_41(box):
    r = box.call("conge_annuel", {"mois_travailles": 6, "date": "2026-01-01"})
    assert r.ok and r.value["jours_acquis"] == 15 and not r.value["plafond_atteint"] and "2,5" in r.text
    r12 = box.call("conge_annuel", {"mois_travailles": 12})
    assert r12.value["jours_acquis"] == 30 and r12.value["plafond_atteint"]
    assert not box.call("conge_annuel", {"mois_travailles": 14}).ok and not box.call("conge_annuel", {"mois_travailles": "beaucoup"}).ok


def test_tool_refuses_instead_of_guessing_when_the_text_is_not_understood(tmp_path):
    kb = make_kb(tmp_path, with_31_41=False)
    r = ToolBox(kb, Retriever(PASSAGES)).call("conge_annuel", {"mois_travailles": 3})
    assert not r.ok and "inconnu" in r.error


def test_periode_essai_gives_both_editions_and_never_chooses(box):
    r = box.call("periode_essai", {"date": "2026-01-01"})
    assert r.ok and r.value["divergence_fr_ar"] and r.value["fr_mois"] == [10, 12] and r.value["ar_mois"] == [6, 12]
    assert "aucun texte réglant ce désaccord" in r.text and "confiance est réduite" in r.text
    assert {s["lang"] for s in r.sources} == {"fr", "ar"}


def test_version_en_vigueur(box):
    r = box.call("version_en_vigueur", {"ref": "loi:90-11", "article": "22", "date": "2026-01-01"})
    assert r.ok and "abrogé le 1997-03-12" in r.text and r.value["status"] == "abrogee"


def test_closed_list_and_argument_validation(box):
    assert "liste fermée" in box.call("supprimer_compte", {}).error
    assert "arguments inconnus" in box.call("duree_legale", {"colonne": 1}).error
    assert len(box.schemas()) == 6 and all(s["type"] == "function" for s in box.schemas())


@pytest.mark.parametrize("q,expected", [
    ("Quelle est la durée légale du travail ?", ["duree_legale"]),
    ("Combien d'heures supplémentaires au maximum par semaine ?", ["heures_supplementaires_max"]),
    ("J'ai travaillé 6 mois : combien de jours de congé ?", ["conge_annuel"]),
    ("Quelle est la durée maximale de la période d'essai ?", ["periode_essai"]),
    ("Quelle est mon ancienneté entre 2023-08-15 et 2026-12-07 ?", ["anciennete"]),
    ("Peut-on conclure un contrat de travail à l'oral ?", []),
])
def test_planner(box, q, expected):
    assert [n for n, _ in box.plan(q, "2026-12-07")] == expected


def test_native_function_calling_with_a_fake_model(box):
    class FakeChat:
        def chat(self, messages, tools=None):
            assert len(tools) == 6 and "AUCUN_OUTIL" in messages[0]["content"]
            return {"content": None, "tool_calls": [
                {"id": "c1", "function": {"name": "conge_annuel", "arguments": json.dumps({"mois_travailles": 3})}},
                {"id": "c2", "function": {"name": "rm_rf", "arguments": "{}"}},
                {"id": "c3", "function": {"name": "duree_legale", "arguments": "{pas du json"}}] + [{"id": f"x{i}", "function": {"name": "duree_legale", "arguments": "{}"}} for i in range(5)]}
    res = run_native(FakeChat(), box, "congé pour 3 mois ?", "2026-12-07")
    assert len(res) == MAX_CALLS                                               # plafond d'appels
    assert res[0].ok and res[0].value["jours_acquis"] == 7.5
    assert not res[1].ok and "liste fermée" in res[1].error and not res[2].ok and "JSON" in res[2].error


def test_tool_notes_say_when_a_value_is_unavailable(box):
    notes = tool_notes([box.call("duree_legale", {"date": "2026-01-01"}), box.call("conge_annuel", {"mois_travailles": 40})])
    assert notes[0].startswith("RÉSULTAT D'OUTIL duree_legale") and "ne pas inventer" in notes[1]
