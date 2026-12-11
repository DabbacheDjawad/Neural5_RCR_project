"""Semaine 5 : mise à jour du corpus (détection des textes qui modifient la loi 90-11, numéros manquants)."""
import csv

from jurideazor.maj import detect_amending_candidates, nouveaux_numeros
from week4_fixtures import make_db


def _db_with_texts():
    c = make_db()
    c.execute("UPDATE texts SET title = ?, body = ? WHERE id = 2", (
        "Loi n° 91-29 du 21 décembre 1991 modifiant et complétant la loi n° 90-11 du 21 avril 1990 relative aux relations de travail.", "x"))
    c.execute("UPDATE texts SET title = ?, body = ? WHERE id = 4", (
        "Ordonnance n° 97-03 fixant la durée légale du travail.",
        "Art. 8. — Sont abrogées toutes dispositions contraires, notamment les articles 22 à 26 de la loi n° 90-11 du 21 avril 1990."))
    c.execute("UPDATE texts SET title = ?, body = ? WHERE id = 7", (
        "Loi n° 91-30 portant loi de finances", "Vu la loi n° 90-11 du 21 avril 1990 relative aux relations de travail ; Art. 1. — Les crédits sont ouverts."))
    return c


def test_detector_finds_title_and_body_signals_but_not_a_simple_citation():
    c = _db_with_texts()
    got = {x.ref: x for x in detect_amending_candidates(c, known_refs={"loi:91-29"})}
    assert "loi:91-29" in got and got["loi:91-29"].known and "S1 titre" in got["loi:91-29"].signals
    assert "ordonnance:97-03" in got and "S2 corps" in got["ordonnance:97-03"].signals and not got["ordonnance:97-03"].known
    assert "loi:91-30" not in got                            # « Vu la loi 90-11 » : simple visa, pas une modification


def test_missing_issues_come_from_the_index(tmp_path):
    c = make_db()                                            # la base contient 1990/17, 1991/68, 1996/43, 1997/3, 1994/20
    p = tmp_path / "idx.csv"
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "issue", "edition_fr", "edition_ar", "url_fr", "url_ar", "year_fully_probed"])
        for y, n, fr in [(1997, 3, 1), (1997, 4, 1), (1997, 5, 0), (1998, 1, 1)]:
            w.writerow([y, n, fr, 0, "u", "", 1])
    assert nouveaux_numeros(c, p, since_year=1997) == {1997: [4], 1998: [1]}      # 97/5 n'a pas d'édition FR ; 97/3 est déjà là
