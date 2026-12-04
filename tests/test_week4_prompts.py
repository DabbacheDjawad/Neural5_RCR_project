"""Tests semaine 4 : consignes v1 / v2 et construction du message."""
from jurideazor.reasoning.prompts import SYSTEM_V1, SYSTEM_V2, build_messages, clip, estimate_tokens
from jurideazor.reasoning.refs import ContextItem, REFUS


def item(no="33", content="Le jour de repos est le vendredi.", **kw):
    return ContextItem("loi:90-11", no, "fr", content, date="1990-04-21", etat="en_vigueur", **kw)


def test_v2_has_every_rule_and_the_exact_refusal_sentence():
    for n in range(1, 8):
        assert f"{n}. " in SYSTEM_V2
    assert REFUS["fr"] in SYSTEM_V2 and REFUS["ar"] in SYSTEM_V2
    assert "ABROGÉ" in SYSTEM_V2 and "EXACTEMENT" in SYSTEM_V2 and "édition arabe" in SYSTEM_V2
    assert "refuse" not in SYSTEM_V1.lower() and "cite" not in SYSTEM_V1.lower()      # v1 : volontairement vague


def test_complete_header_notes_and_date():
    system, user, used = build_messages("Quel jour ?", [item()], notes=["note A"], date_ref="2026-11-28")
    assert system == SYSTEM_V2 and len(used) == 1
    assert "DATE DE RÉFÉRENCE : 2026-11-28" in user
    assert "[loi 90-11 art. 33 | texte du 1990-04-21 | EN VIGUEUR]" in user
    assert "- note A" in user and user.rstrip().endswith("QUESTION : Quel jour ?")


def test_simple_header_for_the_plain_rag():
    system, user, _ = build_messages("Quel jour ?", [item()], notes=["ignorée"], date_ref="2026-11-28", version="v1", header="simple")
    assert system == SYSTEM_V1 and "[loi 90-11 art. 33]" in user
    assert "NOTES" not in user and "DATE DE RÉFÉRENCE" not in user and "EN VIGUEUR" not in user


def test_clip_cuts_at_a_sentence_boundary():
    t = "Première phrase. Deuxième phrase assez longue pour dépasser la limite fixée. Troisième."
    c = clip(t, 50)
    assert c.startswith("Première phrase.") and c.endswith("[…]") and len(c) < 60
    assert clip("court", 50) == "court"


def test_budget_drops_the_last_passages_first():
    gros = [item(str(i), "mot " * 800) for i in range(1, 8)]
    system, user, used = build_messages("Q ?", gros, max_chars=900, max_tokens=900)
    assert 0 < len(used) < 7 and used == gros[:len(used)]
    assert estimate_tokens(system) + estimate_tokens(user) <= 900 or len(used) == 0


def test_no_passage_still_builds_a_message():
    _, user, used = build_messages("Q ?", [])
    assert used == [] and "(aucun)" in user
