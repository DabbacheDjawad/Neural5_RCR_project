"""Semaine 5 : pipeline complet avec conflits, outils et explication (faux modèle, aucun appel réseau)."""
import json

import pytest

from jurideazor.reasoning.explain import explain
from jurideazor.reasoning.rag import RagPipeline, format_answer
from jurideazor.reasoning.retrieve import Retriever
from jurideazor.reasoning.tools import ToolBox
from week5_fixtures import FakeLLM, PASSAGES, TODAY, make_kb


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    return make_kb(tmp_path_factory.mktemp("kb"))


def pipe(kb, reply, tools="plan", passages=PASSAGES, llm=None):
    llm = llm or FakeLLM(reply)
    return RagPipeline(Retriever(passages), llm, kb, "regles", seuil_dense=None, today=TODAY, tools=tools), llm


def test_tool_result_reaches_the_prompt_and_numbers_are_not_flagged(kb):
    p, llm = pipe(kb, "La durée légale est de 40 heures [ordonnance 97-03 art. 2]. Le plafond d'heures supplémentaires est de 8 heures par semaine [loi 90-11 art. 31].")
    a = p.answer("Quelle est la durée légale du travail et combien d'heures supplémentaires au maximum ?")
    assert [t.name for t in a.tools] == ["heures_supplementaires_max"] and a.tools[0].ok
    prompt = llm.calls[-1][1]
    assert "RÉSULTAT D'OUTIL heures_supplementaires_max" in prompt and "8 h par semaine" in prompt
    keys = {it.key for it in a.items}
    assert ("loi:90-11", "31") in keys and ("ordonnance:97-03", "2") in keys          # sources de l'outil jointes : citables
    assert a.verification.count("citation_fausse") == 0 and a.verification.count("nombre_absent") == 0
    assert any("OUTIL heures_supplementaires_max" in t for t in a.trace)
    e = explain(a)
    assert "outil:heures_supplementaires_max" in e.trajectory and any(s.id == "outils" for s in e.steps)


def test_tools_off_by_default_and_no_tool_when_no_intent(kb):
    p, _ = pipe(kb, "La durée légale est de 44 heures [loi 90-11 art. 22].", tools="off")
    assert p.answer("Quelle était la durée légale du travail en 1995 ?").tools == []
    p2, _ = pipe(kb, "Le jour de repos est le vendredi [loi 90-11 art. 33].")
    assert p2.answer("Quel est le jour de repos hebdomadaire ?").tools == []


def test_native_mode_costs_one_extra_call_and_uses_the_models_choice(kb):
    class Chat(FakeLLM):
        def chat(self, messages, tools=None):
            self.stats["api_calls"] += 1
            return {"tool_calls": [{"id": "1", "function": {"name": "conge_annuel", "arguments": json.dumps({"mois_travailles": 4})}}]}
    llm = Chat("Vous avez droit à 10 jours [loi 90-11 art. 41].")
    p, _ = pipe(kb, None, tools="native", llm=llm)
    a = p.answer("J'ai travaillé 4 mois, combien de jours de congé ai-je acquis ?")
    assert a.tools[0].ok and a.tools[0].value["jours_acquis"] == 10 and a.llm_calls == 2 and a.api_calls == 2


def test_fr_ar_divergence_goes_through_conflicts_with_both_editions_shown(kb):
    p, llm = pipe(kb, "L'édition française donne dix (10) mois, l'édition arabe six (06) mois ; aucun texte ne tranche [loi 90-11 art. 18].", tools="plan")
    a = p.answer("Quelle est la durée maximale de la période d'essai ?")
    assert [c.kind for c in a.conflicts] == ["fr_ar"] and a.tools[0].name == "periode_essai"
    e = explain(a)
    assert e.confidence.level == "moyenne" and any(s.id == "conflits" and s.status == "warn" for s in e.steps)
    out = format_answer(a, trace=True)
    assert "CONFLITS :" in out and "OUTILS (calculs faits par le programme)" in out and "aucun texte réglant ce désaccord" in out


def test_values_conflict_between_a_decree_and_a_law_is_resolved_by_hierarchy(kb):
    passages = PASSAGES + [{"pid": "d", "text_ref": "decret_executif:94-77", "lang": "fr", "article_no": "3",
                            "content": "Art. 3. — La durée légale hebdomadaire de travail est de quarante six (46) heures.", "source_url": "https://j/d", "date": "1994-04-09"}]
    p, _ = pipe(kb, "La durée légale est de 40 heures [ordonnance 97-03 art. 2].", tools="off", passages=passages)
    a = p.answer("Quelle est la durée légale hebdomadaire de travail aujourd'hui ?")
    vc = [c for c in a.conflicts if c.kind == "valeurs"]
    assert vc and vc[0].resolved and vc[0].winner == ("ordonnance:97-03", "2") and "hiérarchie" in vc[0].principle
    assert any(n.startswith("CONFLIT") for n in a.notes)
