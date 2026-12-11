"""Semaine 5 : contrôles de traçabilité de la feuille de relecture du graphe."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("graph_verif", Path(__file__).resolve().parents[1] / "scripts" / "graph_verif.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)


def row(**kw):
    base = {"relation_id": "modifie|a|b", "type": "modifie", "attribue_a": "Djawad", "relecture_par": "Oussama", "page_pdf": "", "verifie_par": "",
            "relu_par": "", "statut": "", "remarque": ""}
    return {**base, **kw}


def test_unverified_line_has_no_problem():
    assert gv.check_line(row(), {}) == []


def test_verified_line_needs_page_and_a_real_name():
    errs = gv.check_line(row(statut="verifie"), {})
    assert any("page_pdf" in e for e in errs) and any("verifie_par" in e for e in errs)
    assert gv.check_line(row(statut="verifie", page_pdf="3", verifie_par="Djawad"), {}) == []


def test_second_reader_must_be_someone_else_and_not_a_placeholder():
    ok = dict(statut="verifie", page_pdf="3", verifie_par="Djawad")
    assert any("AUTRE" in e for e in gv.check_line(row(**ok, relu_par="Djawad Dabbache"), {}))
    assert any("nom à remplir" in e for e in gv.check_line(row(**ok, relu_par="NOM_DU_BINOME"), {}))
    assert gv.check_line(row(**ok, relu_par="Oussama"), {}) == []


def test_error_needs_a_remark_and_producer_cannot_verify_own_relation():
    assert any("remarque" in e for e in gv.check_line(row(statut="erreur", page_pdf="3", verifie_par="Siradj"), {}))
    errs = gv.check_line(row(statut="verifie", page_pdf="3", verifie_par="Siradj"), {"modifie": "siradj"})
    assert any("PRODUIT" in e for e in errs)


def test_wilson_interval_is_sane():
    lo, hi = gv.wilson(18, 20)
    assert 0.69 < lo < 0.72 and 0.97 < hi < 0.99
    assert gv.wilson(0, 0) == (0.0, 1.0)
