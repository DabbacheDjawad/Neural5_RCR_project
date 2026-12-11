"""Semaine 5 : CER / WER alignés par ligne (insensibles à l'ordre des colonnes)."""
from jurideazor.arabic_entry import error_rates
from jurideazor.ocr_metrics import aligned_error_rates, approx_substring_distance

L1 = "المادة 14 : يعتبر عقد العمل المبرم لمدة محدودة خلافا لما تنص عليه احكام هذا القانون"
L2 = "المادة 15 : يمكن ان يبرم عقد العمل لمدة محدودة في الحالات التالية فقط وفق الشروط"
L3 = "المادة 16 : يجب على المؤسسات المستخدمة ان تخصص مناصب عمل للاشخاص المعوقين"


def test_substring_distance():
    assert approx_substring_distance("abc", "xxabcxx") == 0
    assert approx_substring_distance("abc", "xxabxcxx") == 1
    assert approx_substring_distance(["a", "b"], ["z", "a", "b", "y"]) == 0
    assert approx_substring_distance("", "abc") == 0


def test_column_order_and_extra_text_do_not_count_as_errors():
    truth = "\n".join([L1, L2, L3])
    ocr = "\n".join(["نص اخر لا علاقة له بالصفحة " * 6, L3, L1, "سطر زائد في عمود اخر " * 5, L2])       # colonnes permutées + texte en trop
    al = aligned_error_rates(ocr, truth)
    assert al["cer_aligne"] == 0 and al["wer_aligne"] == 0 and al["lignes_exactes"] == 3
    assert error_rates(ocr, truth)["cer"] > 0.5                                           # la mesure globale de la semaine 4 s'effondre


def test_real_character_errors_are_counted():
    truth = "\n".join([L1, L2])
    ocr = L1.replace("عقد", "عقل") + "\n" + L2
    al = aligned_error_rates(ocr, truth)
    assert 0 < al["cer_aligne"] < 0.05 and al["lignes_exactes"] == 1
    assert al["pires_lignes"][0].text.startswith("المادة 14")


def test_short_lines_are_ignored():
    assert aligned_error_rates("abc", "12\nxx")["lignes"] == 0


def test_placeholder_reviewer_is_rejected_by_the_arabic_entry_validator():
    """Constaté en semaine 4 : relu_par = « NOM_DU_BINOME » passait la validation, alors qu'aucune relecture n'avait eu lieu."""
    from jurideazor import arabic_entry as ae
    base = {"article": "16", "statut": "saisie_manuelle", "page_jo": 564, "saisi_par": "Oussama", "relu_par": "Moncef", "date_saisie": "2026-12-08",
            "texte": "المادة 16 : نص"}
    assert ae.validate_entries([base]) == []
    for bad in ("NOM_DU_BINOME", "à remplir", "...", "XXX", "?"):
        assert any("texte à remplir" in e for e in ae.validate_entries([{**base, "relu_par": bad}])), bad


def test_manual_arabic_text_reaches_the_database():
    """Constaté en semaine 5 : les 13 articles saisis à la main alimentaient l'index mais pas la base (qui gardait l'ancien texte OCR)."""
    from jurideazor import arabic_entry as ae
    from week4_fixtures import make_db
    conn = make_db()
    rows = [{"article_no": "18", "content": "المادة 18 : نص مصحح مسجل بالاعتماد على صورة الصفحة"}]
    assert ae.db_differences(conn, rows) == [("18", "différent")]
    assert ae.sync_manual_to_db(conn, rows) == (1, 0)
    assert ae.db_differences(conn, rows) == []
    assert ae.sync_manual_to_db(conn, rows) == (0, 1)                                   # idempotent
    assert ae.db_differences(conn, [{"article_no": "999", "content": "x"}]) == [("999", "absent")]
