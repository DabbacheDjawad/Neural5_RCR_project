"""Tests semaine 4 : articles arabes manquants, saisie manuelle sourcée, taux d'erreur de l'OCR.

Lancer : python -m pytest tests/test_week4_arabe.py -q
Les tests « données réelles » (début du fichier) sont ignorés si data/articles/90-11.jsonl est absent.
"""
import json
from pathlib import Path

import pytest

from jurideazor import arabic_entry as ae

ROOT = Path(__file__).resolve().parents[1]
HAS_DATA = (ROOT / "data/articles/90-11.jsonl").exists() and (ROOT / ae.AR_TEXT).exists()


@pytest.mark.skipif(not HAS_DATA, reason="données absentes")
def test_real_data_counts_match_the_week3_report():
    fr, ar = ae.load_articles(ROOT)
    assert ae.total_articles(fr, ar) == 158 and len(ae.numbered(ar)) >= 145
    # les 13 articles manquants du rapport de la semaine 3 ; la liste ne peut que rétrécir (meilleur OCR)
    assert set(ae.missing_ar(fr, ar)) <= {16, 35, 49, 60, 69, 70, 79, 85, 88, 90, 92, 93, 100}


@pytest.mark.skipif(not HAS_DATA, reason="données absentes")
def test_missing_articles_are_located_between_their_neighbours():
    fr, ar = ae.load_articles(ROOT)
    located = ae.locate((ROOT / ae.AR_TEXT).read_text(encoding="utf-8"), ae.numbered(ar))
    nb = ae.neighbours(16, located)
    assert (nb["avant"], nb["apres"]) == (15, 17) and nb["page_avant"] == nb["page_apres"] == 4
    assert ae.jo_page_estimate(4) == 564


# ---------- saisie manuelle ----------
def entry(**kw):
    e = {"article": "16", "statut": "saisie_manuelle", "page_jo": 564, "saisi_par": "Oussama", "relu_par": "Moncef",
         "date_saisie": "2026-12-01", "texte": "المادة 16 : نص مسجل بعناية من الصورة", "remarque": None}
    e.update(kw)
    return e


def test_template_entries_are_to_do():
    t = ae.template_entries([16, 35])
    assert [e["article"] for e in t] == ["16", "35"] and all(e["statut"] == "a_saisir" for e in t)
    assert ae.validate_entries(t) == []                  # un modèle vide est valide : rien n'est encore déclaré saisi


def test_valid_manual_entry():
    assert ae.validate_entries([entry()]) == []


@pytest.mark.parametrize("field", ["page_jo", "saisi_par", "relu_par", "date_saisie", "texte"])
def test_manual_entry_needs_its_provenance(field):
    errs = ae.validate_entries([entry(**{field: None})])
    assert any(field in e for e in errs)


def test_reviewer_must_be_another_person():
    assert any("AUTRE personne" in e for e in ae.validate_entries([entry(relu_par="oussama")]))


def test_text_must_start_with_the_article_number():
    assert any("المادة 16" in e for e in ae.validate_entries([entry(texte="المادة 17 : نص")]))
    assert ae.validate_entries([entry(texte="المادة ١٦ : نص")]) == []                 # chiffres arabes-indiens acceptés


def test_illegible_article_needs_a_reason_and_no_text():
    ok = {"article": "35", "statut": "source_illisible", "saisi_par": "Amin", "remarque": "page 6 : tache d'encre sur le titre"}
    assert ae.validate_entries([ok]) == []
    assert ae.validate_entries([{**ok, "remarque": None}])
    assert ae.validate_entries([{**ok, "texte": "المادة 35 : ..."}])


def test_unknown_status_and_duplicates_are_rejected():
    assert any("statut" in e for e in ae.validate_entries([entry(statut="ok")]))
    assert any("deux fois" in e for e in ae.validate_entries([entry(), entry()]))


def test_export_is_separate_and_marked_as_manual(tmp_path):
    (tmp_path / "data/articles").mkdir(parents=True)
    n = ae.export_manual(tmp_path, [entry(), {"article": "35", "statut": "source_illisible", "saisi_par": "A", "remarque": "x"}], {"16": {"parent_path": "TITRE II"}})
    assert n == 1                                          # l'article illisible n'est PAS exporté : le système dira qu'il ne le trouve pas
    row = json.loads((tmp_path / ae.OUT_JSONL).read_text(encoding="utf-8").splitlines()[0])
    assert row["provenance"] == "saisie_manuelle" and row["page_jo"] == 564 and row["relu_par"] == "Moncef"
    assert row["id"] == "90-11:ar:16" and row["lang"] == "ar" and row["parent_path"] == "TITRE II"
    ae.export_manual(tmp_path, [], {})
    assert not (tmp_path / ae.OUT_JSONL).exists()


# ---------- taux d'erreur de l'OCR ----------
def test_levenshtein():
    assert ae.levenshtein("kitten", "sitting") == 3 and ae.levenshtein("", "abc") == 3 and ae.levenshtein("abc", "abc") == 0
    assert ae.levenshtein(["12", "06"], ["12", "60"]) == 1


def test_normalize_ignores_diacritics_digits_and_letter_variants():
    assert ae.normalize("المَادّة ١٨") == ae.normalize("المادة 18")
    assert ae.normalize("أشهر") == ae.normalize("اشهر") and ae.normalize("مدة") == ae.normalize("مده")


def test_identical_text_has_zero_error():
    t = "المادة 18 : لا تتعدى مدة التجربة ستة (06) أشهر ويمكن رفعها الى اثنى عشر (12) شهرا"
    r = ae.error_rates(t, t)
    assert r["cer"] == 0 and r["wer"] == 0 and r["der"] == 0 and r["chiffres_inverses"] == 0


def test_digit_errors_and_inverted_numbers_are_counted():
    truth = "المادة 18 مدة ستة (06) اشهر و 12 شهرا"
    ocr = "المادة 18 مدة ستة (60) اشهر و 21 شهرا"
    r = ae.error_rates(ocr, truth)
    assert r["nombres_verite"] == 3 and r["nombres_exacts"] == 1
    assert r["der"] > 0.5 and r["chiffres_inverses"] == 2          # 06 -> 60 et 12 -> 21
    assert 0 < r["cer"] < 0.2


def test_page_text_extraction(tmp_path):
    p = tmp_path / "A.txt"
    p.write_text("<<<PAGE 1>>>\nalpha\n<<<PAGE 2>>>\nbeta\n", encoding="utf-8")
    assert ae.page_text(tmp_path, 2, Path("A.txt")).strip() == "beta"
    with pytest.raises(ValueError):
        ae.page_text(tmp_path, 3, Path("A.txt"))
