"""Tests semaine 4 : base de faits, règles juridiques R1..R15, dossier juridique.

Lancer : python -m pytest tests/test_week4_rules.py -q
Les tests « base réelle » (fin du fichier) utilisent data/jurideazor.sqlite et sont ignorés si la semaine 3 n'a pas été exécutée.
"""
import sqlite3
from pathlib import Path

import pytest

from week4_fixtures import make_db, write_amendements
from jurideazor.reasoning.engine import Not
from jurideazor.reasoning.facts import load_facts, numerals_signature, relations_ready
from jurideazor.reasoning.legal import Candidate, LegalKB
from jurideazor.reasoning.rules import BUILTINS, PREDICATES, build_engine, incompatibles, meme_famille

ROOT = Path(__file__).resolve().parents[1]
L = "loi:90-11"


@pytest.fixture(scope="module")
def kb(tmp_path_factory):
    return LegalKB(make_db(), write_amendements(tmp_path_factory.mktemp("am") / "amendements.yaml"))


# ---------- vocabulaire ----------
def test_every_atom_uses_a_declared_predicate_with_the_right_arity():
    eng = build_engine()
    for r in eng.rules:
        atoms = [r.head] + [c.atom if isinstance(c, Not) else c for c in r.body if isinstance(c, Not) or (isinstance(c, tuple) and not eng._is_test(c))]
        for a in atoms:
            assert a[0] in PREDICATES, f"{r.name} : prédicat inconnu {a[0]}"
            assert len(a) - 1 == PREDICATES[a[0]][0], f"{r.name} : arité de {a[0]}"


def test_loaded_facts_follow_the_vocabulary(kb):
    for f in kb.static_facts:
        assert f[0] in PREDICATES and len(f) - 1 == PREDICATES[f[0]][0], f
        assert PREDICATES[f[0]][1] == "fait"


# ---------- faits ----------
def test_relations_ready_flag():
    assert relations_ready(make_db())
    empty = sqlite3.connect(":memory:")
    from jurideazor.db import SCHEMA
    empty.executescript(SCHEMA)
    assert not relations_ready(empty)


def test_effect_date_replaces_signature_date(kb):
    texte = {f[1]: f for f in kb.static_facts if f[0] == "texte"}
    assert texte["ordonnance:97-03"][4] == "1997-03-12"      # signée le 1997-01-11, abroge à partir du 12 mars
    assert texte["ordonnance:96-21"][4] == "1996-07-10"
    assert texte[L][4] == "1990-04-21"


def test_open_ended_version_uses_far_future(kb):
    v = [f for f in kb.static_facts if f[0] == "version" and f[2] == L and f[3] == "12" and f[4] == "fr" and f[5] == "1996-07-10"][0]
    assert v[6] == "9999-12-31"


def test_renvois_loaded_from_yaml(kb):
    assert ("repris_dans", L, "22", "ordonnance:97-03", "2") in kb.static_facts


def test_numerals_signature():
    assert numerals_signature("dix (10) mois, douze (12) mois") == "10,12"
    assert numerals_signature("ستة (06) اشهر ... (12) شهرا") == "6,12"
    assert numerals_signature("quinze jours") == ""


def test_builtins():
    assert meme_famille("12", "12 bis") and meme_famille("73", "73-4") and not meme_famille("12", "12")
    assert not meme_famille("12", "13")
    assert incompatibles("10,12", "6,12") and not incompatibles("10,12", "10,12")
    assert not incompatibles("", "6,12") and not incompatibles("3", "3,4")


# ---------- version en vigueur à une date (mêmes attentes que tests/test_week3.py) ----------
def test_version_1993_is_initial_and_flagged(kb):
    r = kb.version_at(L, "12", "1993-01-01")
    assert r["status"] == "en_vigueur" and r["version"]["valid_from"] == "1990-04-21"
    assert r["remplacee_depuis"] == "1996-07-10"


def test_current_version_comes_from_96_21(kb):
    r = kb.version_at(L, "12", "2020-01-01")
    assert r["version"]["source"] == "ordonnance:96-21" and r["remplacee_depuis"] is None


def test_abrogated_article_is_never_current_and_points_to_replacement(kb):
    r = kb.version_at(L, "22", "2000-01-01")
    assert r["status"] == "abrogee" and r["abroge_par"]["texte"] == "ordonnance:97-03"
    assert r["regle_actuelle"] == [("ordonnance:97-03", "2")]
    assert kb.version_at(L, "22", "1995-01-01")["status"] == "en_vigueur"


def test_abrogation_takes_effect_at_publication_not_signature(kb):
    assert kb.version_at(L, "22", "1997-02-01")["status"] == "en_vigueur"     # signée le 11/01, effet le 12/03
    assert kb.version_at(L, "22", "1997-03-12")["status"] == "abrogee"


def test_article_created_later_does_not_exist_before(kb):
    assert kb.version_at(L, "87 bis", "1993-01-01")["status"] == "inexistant"
    assert kb.version_at(L, "87 bis", "2000-01-01")["status"] == "en_vigueur"
    assert kb.version_at(L, "999", "2000-01-01")["status"] == "inconnu"


def test_divergence_fr_ar_on_article_18(kb):
    assert kb.version_at(L, "18", "2026-11-28")["divergence_fr_ar"] is True
    assert kb.version_at(L, "12", "2026-11-28")["divergence_fr_ar"] is False


# ---------- dossier juridique ----------
def cand(ref, no, content="", lang="fr", **kw):
    return Candidate(ref=ref, no=no, lang=lang, content=content, **kw)


def lookup_97_03(ref, no, lang):
    return ("Art. 2. — La durée légale hebdomadaire du travail est fixée à quarante (40) heures.", "https://joradp.test/97-03") if (ref, no) == ("ordonnance:97-03", "2") else None


def test_abrogated_candidate_is_replaced_by_current_rule(kb):
    d = kb.analyse([cand(L, "22")], "2026-11-28", content_lookup=lookup_97_03)
    assert [it.key for it in d.items] == [("ordonnance:97-03", "2")]
    assert d.items[0].origin == "regle_actuelle" and "quarante (40)" in d.items[0].content
    assert any("ABROGÉ" in n for n in d.notes)
    assert (L, "22", "abrogé depuis le 1997-03-12 par ordonnance 97-03") in d.excluded
    text = " ".join(d.trace)
    assert "R3 abrogation" in text and "R10" in text


def test_same_question_in_1995_keeps_the_old_rule_and_announces_the_change(kb):
    d = kb.analyse([cand(L, "22")], "1995-01-01", content_lookup=lookup_97_03)
    assert [it.key for it in d.items] == [(L, "22")] and "quarante quatre (44)" in d.items[0].content
    assert any("abrogée le 1997-03-12" in n for n in d.items[0].notes)


def test_text_not_yet_in_force_is_excluded(kb):
    d = kb.analyse([cand("ordonnance:97-03", "4", "disposition sans renvoi connu")], "1995-01-01")
    assert d.items == [] and d.excluded[0][2].startswith("texte pas encore en vigueur")


def test_recent_text_retrieved_for_an_old_date_points_back_to_the_rule_of_the_time(kb):
    """La recherche renvoie l'ord. 97-03 art. 2 ; la question date de 1995 : la règle de l'époque est l'art. 22 (44 h)."""
    d = kb.analyse([cand("ordonnance:97-03", "2", "durée légale 40 heures")], "1995-01-01")
    assert [it.key for it in d.items] == [(L, "22")] and d.items[0].origin == "regle_de_l_epoque"
    assert "quarante quatre (44)" in d.items[0].content and any("remplacé plus tard par ordonnance 97-03 art. 2" in n for n in d.items[0].notes)
    assert any(t.startswith("R16") for t in d.trace) and d.excluded[0][1] == "2"
    # aujourd'hui, la même recherche ne renvoie rien en arrière
    assert [it.key for it in kb.analyse([cand("ordonnance:97-03", "2", "x")], "2026-11-28").items] == [("ordonnance:97-03", "2")]


def test_posteriority_needs_two_shared_themes(kb):
    un_theme = "Le salaire est versé à la fin du mois"
    d = kb.analyse([cand(L, "87", un_theme), cand("loi:91-30", "1", un_theme)], "2000-01-01")
    assert not [f for f in d.kb.facts_of("prevaut") if f[5] == "postériorité"]


def test_article_not_yet_created_is_excluded(kb):
    d = kb.analyse([cand(L, "87 bis")], "1992-01-01")
    assert d.items == [] and "inexistant" in d.excluded[0][2]


def test_version_at_date_replaces_the_retrieved_content(kb):
    """La recherche renvoie la rédaction de 1990 ; en 2026 la règle en vigueur est celle de 1996."""
    d = kb.analyse([cand(L, "12", FR12_1990_TEXT)], "2026-11-28")
    it = d.items[0]
    assert "temporaires par nature" in it.content and it.date == "1996-07-10" and it.url.endswith("/texte/3")
    d1993 = kb.analyse([cand(L, "12", FR12_1990_TEXT)], "1993-01-01")
    assert "temporaires par nature" not in d1993.items[0].content
    assert any("remplacée le 1996-07-10 par ordonnance 96-21" in n for n in d1993.items[0].notes)
    assert any("loi 90-11 art. 12 : cette version sera remplacée" in n for n in d1993.all_notes())


FR12_1990_TEXT = "Art. 12. — Le contrat de travail peut être conclu pour une durée déterminée"


def test_sibling_articles_are_joined(kb):
    d = kb.analyse([cand(L, "12")], "2026-11-28")
    assert [it.key for it in d.items] == [(L, "12"), (L, "12 bis")]
    assert d.items[1].origin == "complement" and any("R12" in t for t in d.trace)
    d73 = kb.analyse([cand(L, "73")], "2026-11-28", join_limit=2)
    assert [it.key for it in d73.items] == [(L, "73"), (L, "73-2"), (L, "73-4")]


def test_divergence_note_reaches_the_dossier(kb):
    d = kb.analyse([cand(L, "18")], "2026-11-28", lang="ar")
    assert d.items[0].lang == "ar" and "ستة" in d.items[0].content
    assert any("divergence" in n for n in d.all_notes()) and any("R11" in t for t in d.trace)
    notes = " ".join(d.all_notes())
    # Semaine 5 (réponse de l'enseignant, 05/12/2026) : l'arabe est une référence d'AFFICHAGE, pas une règle de décision cachée
    assert "fait foi" not in notes and "ne pas choisir une édition en silence" in notes
    assert "aucun texte réglant ce désaccord" in notes and "dix (10) mois" in notes          # le texte de l'autre édition est joint
    assert any(t.startswith("R17") for t in d.trace)                                         # confiance réduite
    assert "ستة" not in kb.analyse([cand(L, "18")], "2026-11-28", lang="fr").items[0].content


def test_hierarchy_rule_loi_over_decret(kb):
    snmg = "Le salaire national minimum garanti est fixé par décret"
    d = kb.analyse([cand(L, "87", snmg), cand("decret_executif:94-77", "1", snmg)], "2000-01-01")
    assert any(f[1:] == (L, "87", "decret_executif:94-77", "1", "hiérarchie") for f in d.kb.facts_of("prevaut"))
    assert any("l'emporte sur" in n and "hiérarchie" in n for n in d.notes)
    assert not any(f[1:3] == ("decret_executif:94-77", "1") for f in d.kb.facts_of("prevaut"))


def test_posteriority_between_unrelated_texts_of_same_rank(kb):
    t = "La durée légale du travail et le salaire minimum sont fixés ainsi"      # deux thèmes : duree_travail et salaire
    d = kb.analyse([cand(L, "87", t), cand("loi:91-30", "1", t)], "2000-01-01")
    assert ("prevaut", "loi:91-30", "1", L, "87", "postériorité") in d.kb.facts


def test_no_posteriority_between_a_text_and_its_amending_text(kb):
    """91-29 modifie 90-11 : la différence entre les deux se règle par les versions, pas par la règle de postériorité."""
    t = "Le licenciement pour faute grave selon le règlement intérieur"
    d = kb.analyse([cand(L, "73", t, ), cand("loi:91-29", "1", t)], "2000-01-01")
    assert not [f for f in d.kb.facts_of("prevaut") if f[5] == "postériorité"]


def test_circular_has_indicative_value(kb):
    d = kb.analyse([cand("circulaire:99-1", None, "Instruction sur le congé annuel")], "2026-11-28")
    assert d.items[0].notes and "interprétation de l'administration" in d.items[0].notes[0]


def test_abrogated_without_known_replacement_searches_the_abrogating_text(tmp_path):
    kb2 = LegalKB(make_db())          # pas de amendements.yaml : aucune reprise référencée
    called = []

    def search(ref):
        called.append(ref)
        return [cand("ordonnance:97-03", "2", "Art. 2. — quarante (40) heures", url="u")]
    d = kb2.analyse([cand(L, "22")], "2026-11-28", search_in_text=search)
    assert called == ["ordonnance:97-03"] and d.items[0].origin == "texte_abrogeant"
    assert any("R13" in t for t in d.trace)


def test_what_if_the_date_changes(kb):
    d = kb.analyse([cand(L, "22")], "2026-11-28")
    w = d.kb.what_if(remove=[("date_ref", "2026-11-28")], add=[("date_ref", "1995-01-01")])
    assert any(f[0] == "abrogue" for f in w.lost) and any(f[0] == "applicable" and f[2:4] == (L, "22") for f in w.gained)


def test_proof_trace_is_readable(kb):
    d = kb.analyse([cand(L, "22")], "2026-11-28")
    proof = "\n".join(d.proofs["R3 abrogation : loi 90-11 art. 22 est abrogé depuis le 1997-03-12 par ordonnance 97-03 : il ne doit pas être présenté comme actuel"]
                      if False else next(v for k, v in d.proofs.items() if k.startswith("R3")))
    assert "abroge(ordonnance:97-03, loi:90-11, 22)   [fait]" in proof and "date_ref(2026-11-28)   [paramètre]" in proof


# ---------- base réelle (après scripts/build_versions.py) ----------
@pytest.fixture(scope="module")
def real():
    db = ROOT / "data" / "jurideazor.sqlite"
    if not db.exists():
        pytest.skip("base absente")
    k = LegalKB(sqlite3.connect(db), ROOT / "data" / "amendements.yaml")
    if not k.ready:
        pytest.skip("lancer d'abord : python scripts/build_versions.py (ou git pull)")
    return k


def test_real_db_same_expectations_as_week3(real):
    assert real.version_at(L, "12", "1993-01-01")["remplacee_depuis"] == "1996-07-10"
    assert real.version_at(L, "12", "2020-01-01")["version"]["source"] == "ordonnance:96-21"
    r = real.version_at(L, "22", "2000-01-01")
    assert r["status"] == "abrogee" and r["abroge_par"]["texte"] == "ordonnance:97-03"
    assert real.version_at(L, "87 bis", "1993-01-01")["status"] == "inexistant"
    assert real.version_at(L, "18", "2026-11-28")["divergence_fr_ar"]


def test_real_db_renvoi_from_art_22_to_ordonnance_97_03(real):
    assert real.version_at(L, "22", "2026-11-28")["regle_actuelle"] == [("ordonnance:97-03", "2")]
