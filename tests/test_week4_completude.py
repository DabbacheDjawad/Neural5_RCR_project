"""Tests semaine 4 : sommaire des JO (complétude) et mesure du filtre sur échantillon indépendant.

Lancer : python -m pytest tests/test_week4_completude.py -q
"""
from pathlib import Path

import pytest

from jurideazor.completude import filter_metrics, sommaire_entries, wilson

ROOT = Path(__file__).resolve().parents[1]

SOMMAIRE = """
<<<PAGE 1>>>
36è ANNEE
<<<PAGE 2>>>
Ordonnance n° 97-01 du 2 Ramadhan 1417 correspondant au 11 janvier 1997 instituant l'indemnité de chômage-intempéries
pour les travailleurs des secteurs du bâtiment
Ordonnance n° 97-02 du 2 Ramadhan 1417 correspondant au 11 janvier 1997 complétant la loi n° 90-11 du 21 Avril 1990
relative aux relations de travail
Décret exécutif n° 97-32 du 2 Ramadhan 1417 modifiant le décret exécutif n° 95-126 du 29 avril 1995
Décret exécutif du 20 Rajab 1417 mettant fin aux fonctions d'un sous-directeur
<<<PAGE 5>>>
Ordonnance n° 99-99 du 1 janvier 1999 qui est dans le corps du JO, pas au sommaire
"""


def test_sommaire_lists_numbered_texts_only_from_the_first_pages():
    entries, unnumbered = sommaire_entries(SOMMAIRE)
    assert [(e["type"], e["number"]) for e in entries] == [("ordonnance", "97-01"), ("ordonnance", "97-02"), ("decret_executif", "97-32")]
    assert unnumbered == 1                                    # la nomination sans numéro
    assert "relative aux relations de travail" in entries[1]["title"]       # titre sur deux lignes


def test_wilson_interval():
    lo, hi = wilson(0, 60)
    assert lo == 0 and 0.05 < hi < 0.07                       # 0 manqué sur 60 : « jusqu'à ~6 % » et non « 0 % »
    lo, hi = wilson(6, 6)
    assert hi == pytest.approx(1.0) and lo < 0.7                             # 6/6 : le rappel de 100 % de la semaine 2 était très imprécis
    assert wilson(0, 0) == (0.0, 0.0)


def rows(*items):
    return [{"gold": g, "decision_filtre": d} for g, d in items]


def test_filter_metrics_count_unsegmented_texts_as_missed():
    r = rows(("oui", "keep"), ("oui", "review"), ("oui", "non segmenté"), ("oui", "reject"), ("non", "keep"), ("non", "reject"))
    m = filter_metrics(r)
    assert m["rappel_chaine"][:2] == (2, 4) and m["rappel_filtre_seul"][:2] == (2, 3)
    assert m["perdus_avant_filtre"] == 1 and m["faux_keep"] == 1 and m["precision_keep"] == (1, 2)


@pytest.mark.skipif(not (ROOT / "data/text/fr/1997/F1997003.txt").exists(), reason="données absentes")
def test_real_sommaire_of_jo_3_1997_lists_97_01_to_97_04():
    raw = (ROOT / "data/text/fr/1997/F1997003.txt").read_text(encoding="utf-8")
    keys = {(e["type"], e["number"]) for e in sommaire_entries(raw)[0]}
    assert {("ordonnance", "97-01"), ("ordonnance", "97-02"), ("ordonnance", "97-03"), ("ordonnance", "97-04")} <= keys
