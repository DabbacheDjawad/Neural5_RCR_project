"""Semaine 5 : arabe léger et lexique arabe (opt-in ; le comportement par défaut de la semaine 4 ne change pas)."""
from jurideazor.reasoning.retrieve import Retriever, ar_light_stem, expand_query, tokenize


def test_light_stemmer_strips_glued_clitics():
    assert ar_light_stem("للمستخدم") == "مستخدم"        # لـ + ال + مستخدم : « ال » seul ne suffisait pas
    assert ar_light_stem("بالعمل") == "عمل"
    assert ar_light_stem("والعمال") == "عمال"
    assert ar_light_stem("العمل") == "عمل"
    assert ar_light_stem("عمل") == "عمل"                  # trop court pour être racinisé : inchangé
    assert ar_light_stem("المستخدمين") == "مستخدم"        # suffixe pluriel


def test_default_tokenization_is_unchanged_and_latin_words_are_never_touched():
    assert tokenize("للمستخدم", 5) == ["للمست"]           # semaine 4 : racine de 5 lettres, clitique conservé (la cause de l'échec)
    assert tokenize("للمستخدم", 5, light=True) == ["مستخدم"]
    assert tokenize("La durée légale du travail", 5, light=True) == tokenize("La durée légale du travail", 5, light=False)


def test_lexicon_only_applies_when_light_is_on():
    assert expand_query("ما هي فترة التجربة") == "ما هي فترة التجربة"
    assert "تجريبيه" in expand_query("ما هي فترة التجربة", light=True)
    assert "عزل" in expand_query("تسريح بدون سبب", light=True)
    assert expand_query("peut-on me licencier ?", light=True) == expand_query("peut-on me licencier ?")     # le français n'est pas concerné


PASSAGES = [
    {"pid": "a73", "text_ref": "loi:90-11", "lang": "ar", "article_no": "73", "content": "المادة 73 : يتم العزل في حالة ارتكاب العامل اخطاء جسيمة"},
    {"pid": "a18", "text_ref": "loi:90-11", "lang": "ar", "article_no": "18", "content": "المادة 18 : يمكن ان يخضع العامل لمدة تجريبية لا تتعدى ستة اشهر"},
    {"pid": "a33", "text_ref": "loi:90-11", "lang": "ar", "article_no": "33", "content": "المادة 33 : يوم الراحة الاسبوعية هو يوم الجمعة"},
]


def test_light_mode_finds_what_the_default_misses():
    r = Retriever(PASSAGES)
    assert r.light is False
    q = "ما هي المدة القصوى لفترة التجربة"
    assert r.search(q, k=3, mode="bm25") == [] or r.search(q, k=1, mode="bm25")[0].no != "18"
    assert r.search(q, k=1, mode="bm25", light=True)[0].no == "18"
    assert r.search("هل يجوز تسريح العامل", k=1, mode="bm25", light=True)[0].no == "73"
