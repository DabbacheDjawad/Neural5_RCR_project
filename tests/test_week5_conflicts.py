"""Semaine 5 : lecture des quantités, conflits entre articles, audit de cohérence de la base."""
from pathlib import Path

from jurideazor.reasoning.conflicts import audit_corpus, audit_markdown, find_conflicts, links_from_facts
from jurideazor.reasoning.legal import LegalKB
from jurideazor.reasoning.numbers import extract_quantities, values_by_unit, words_to_number
from jurideazor.reasoning.refs import ContextItem
from week4_fixtures import make_db

ROOT = Path(__file__).resolve().parents[1]


def test_words_to_number():
    assert words_to_number("quarante quatre") == 44
    assert words_to_number("quatre-vingt-dix") == 90
    assert words_to_number("vingt et un") == 21
    assert words_to_number("deux et demi") == 2.5
    assert words_to_number("chat") is None


def test_quantities_from_real_article_wordings():
    q = lambda t: sorted((x.value, x.unit) for x in extract_quantities(t))
    assert (44, "heure") in q("fixée à quarante quatre (44) heures par semaine")           # le chiffre entre parenthèses prime
    assert q("à raison de deux jours et demi par mois de travail sans excéder trente jours") == [(2.5, "jour"), (30, "jour")]
    assert q("n'excèdent pas 20 % de la durée légale") == [(20, "%")]
    assert values_by_unit("dix (10) mois, portée à douze (12) mois")["mois"] == {10, 12}
    assert values_by_unit("ستة (06) اشهر كما يمكن ان ترفع الى اثنى عشر (12) شهرا")["mois"] == {6, 12}  # édition arabe
    assert q("rien de chiffré ici") == []


def _item(ref, no, content, etat="en_vigueur"):
    return ContextItem(ref=ref, no=no, lang="fr", content=content, etat=etat)


TEXTS = {"loi:90-11": ("texte", "loi:90-11", "loi", "90-11", "1990-04-21", 2, 0),
         "decret_executif:94-77": ("texte", "decret_executif:94-77", "decret_executif", "94-77", "1994-04-09", 3, 0),
         "ordonnance:97-03": ("texte", "ordonnance:97-03", "ordonnance", "97-03", "1997-03-12", 2, 0),
         "loi:98-01": ("texte", "loi:98-01", "loi", "98-01", "1998-06-01", 2, 0),
         "circulaire:99-1": ("texte", "circulaire:99-1", "circulaire", "99-1", "1999-03-01", 5, 1)}
H44 = "La durée légale de travail est fixée à quarante quatre (44) heures par semaine."
H40 = "La durée légale hebdomadaire du travail est fixée à quarante (40) heures."


def test_hierarchy_decides_between_two_texts_in_force():
    a, b = _item("decret_executif:94-77", "3", H44), _item("loi:90-11", "22", H40)
    (c,) = find_conflicts([a, b], TEXTS, date_ref="1998-01-01")
    assert c.kind == "valeurs" and c.resolved and c.winner == b.key and "hiérarchie" in c.principle
    assert "44" in c.detail and "40" in c.detail


def test_posteriority_applies_at_equal_rank_only_once_both_are_in_force():
    a, b = _item("loi:90-11", "22", H44), _item("loi:98-01", "5", H40)
    (c,) = find_conflicts([a, b], TEXTS, date_ref="1999-01-01")
    assert c.resolved and c.winner == b.key and "postériorité" in c.principle
    (c2,) = find_conflicts([a, b], TEXTS, date_ref="1991-01-01")                 # le texte récent n'est pas encore en vigueur
    assert not c2.resolved and c2.penalty == 1 and "aucune règle" in c2.principle


def test_circular_never_beats_a_law_and_unresolved_is_never_silent():
    a, b = _item("circulaire:99-1", "1", H40), _item("loi:90-11", "22", H44)
    (c,) = find_conflicts([a, b], TEXTS, date_ref="2000-01-01")
    assert c.winner == b.key                                                        # la loi (rang 2) bat la circulaire (rang 5)
    assert "NON RÉSOLU" in Conflict_note_unresolved()


def Conflict_note_unresolved():
    a, b = _item("loi:90-11", "22", H44), _item("loi:98-01", "5", H40)
    (c,) = find_conflicts([a, b], TEXTS, date_ref="1991-01-01")
    return c.note()


def test_text_and_its_amendment_are_versions_not_a_conflict():
    a, b = _item("loi:90-11", "22", H44), _item("ordonnance:97-03", "2", H40)
    assert find_conflicts([a, b], TEXTS, links={("ordonnance:97-03", "loi:90-11")}, date_ref="1998-01-01") == []
    assert find_conflicts([a, _item("ordonnance:97-03", "2", H40, etat="abrogee")], TEXTS, date_ref="1998-01-01") == []   # abrogé : écarté en amont


def test_no_conflict_when_values_overlap_or_themes_differ():
    a = _item("loi:90-11", "18", "La période d'essai ne peut excéder dix (10) mois, portée à douze (12) mois.")
    b = _item("loi:98-01", "9", "La période d'essai est de douze (12) mois au plus.")
    assert find_conflicts([a, b], TEXTS, date_ref="2000-01-01") == []              # 12 est commun : pas de contradiction établie
    c = _item("loi:98-01", "9", "Le congé annuel est de trente (30) jours.")
    assert find_conflicts([a, c], TEXTS, date_ref="2000-01-01") == []


def test_fr_ar_divergence_is_reported_with_reduced_confidence_and_no_winner():
    it = _item("loi:90-11", "18", "dix (10) mois")
    it.flags.append("divergence_fr_ar")
    (c,) = find_conflicts([it], TEXTS, date_ref="2000-01-01")
    assert c.kind == "fr_ar" and c.winner is None and not c.resolved and c.penalty == 1
    assert "absence de preuve" in c.principle


def test_audit_on_the_fixture_base_flags_the_known_divergence_and_nothing_structural():
    f = audit_corpus(make_db())
    assert [x for x in f if x.severity == "erreur"] == []
    assert any(x.check == "divergence FR/AR" and "art. 18" in x.where for x in f)


def test_audit_catches_planted_anomalies():
    c = make_db()
    c.execute("UPDATE article_versions SET valid_to='1990-01-01' WHERE content LIKE 'Art. 87. —%'")          # fin avant début
    c.execute("INSERT INTO relations(src_text_id, relation, target_text_ref, target_article) VALUES (3,'modifie','loi:90-11','999')")
    aid = c.execute("SELECT id FROM articles WHERE article_no='73' AND text_ref='loi:90-11'").fetchone()[0]
    c.execute("INSERT INTO article_versions(article_id, lang, content, valid_from, valid_to, status) VALUES (?,?,?,?,?,?)",
              (aid, "fr", "Art. 73. — doublon", "1995-01-01", None, "en_vigueur"))                           # chevauche la version en vigueur
    kinds = {x.check for x in audit_corpus(c)}
    assert {"intervalle vide", "relation orpheline", "chevauchement"} <= kinds
    md = audit_markdown(audit_corpus(c))
    assert "erreur(s)" in md and "relation orpheline" in md


def test_links_are_read_from_the_knowledge_base_facts():
    kb = LegalKB(make_db(), ROOT / "data" / "amendements.yaml")
    links = links_from_facts(kb.static_facts)
    assert ("ordonnance:97-03", "loi:90-11") in links and ("loi:91-29", "loi:90-11") in links


def test_two_different_quantities_in_the_same_theme_are_not_a_conflict():
    """Cas réel vu pendant le développement : art. 41 (2,5 j/mois, plafond 30 j) et art. 44 modifié (15 jours ouvrables) parlent de choses différentes."""
    a = _item("loi:90-11", "41", "Art. 41. — Le congé rémunéré est calculé à raison de deux jours et demi par mois de travail sans que la durée globale ne puisse excéder trente jours calendaires par année de travail.")
    b = _item("loi:98-01", "44", "Art. 44. — La période supérieure à quinze (15) jours ouvrables du premier mois de recrutement du travailleur est assimilée à un mois de travail.")
    assert find_conflicts([a, b], TEXTS, date_ref="2000-01-01") == []
    c = _item("loi:98-01", "42", "Art. 42. — Un congé supplémentaire de dix (10) jours par année de travail est accordé.")
    assert find_conflicts([a, c], TEXTS, date_ref="2000-01-01") == []


def test_comparable_sentences_are_required_and_reported():
    a, b = _item("loi:90-11", "22", H44), _item("loi:98-01", "5", H40)
    (c,) = find_conflicts([a, b], TEXTS, date_ref="1999-01-01")
    assert any("phrases comparables" in p for p in c.proof)
