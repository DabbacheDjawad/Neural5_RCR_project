"""Petite base de test pour la semaine 4 : reproduit en miniature les cas réels de la loi 90-11.

Cas couverts : art. 12 (modifié en 1996, 12 bis créé), art. 22 (abrogé en 1997, repris dans l'ord. 97-03 art. 2),
art. 18 (FR « dix (10) mois » / AR « ستة (06) أشهر »), art. 73 (modifié en 1991), art. 87 bis (créé en 1994),
un décret exécutif (rang 3) sur le SNMG, une loi sans lien et une circulaire (inventée, pour tester la règle R7).
"""
import sqlite3

import yaml

from jurideazor.db import SCHEMA

FR12_1990 = "Art. 12. — Le contrat de travail peut être conclu pour une durée déterminée dans les cas expressément prévus ci-après : travaux non renouvelables ; remplacement ; travaux périodiques ; surcroît de travail."
FR12_1996 = FR12_1990 + " — lorsqu'il s'agit d'activités ou d'emplois à durée limitée ou temporaires par nature."


def make_db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.executescript(SCHEMA)
    for i, (y, n, ed) in enumerate([(1990, 17, "fr"), (1991, 68, "fr"), (1996, 43, "fr"), (1997, 3, "fr"), (1994, 20, "fr")], 1):
        c.execute("INSERT INTO issues(id, year, number, edition, url) VALUES (?,?,?,?,?)", (i, y, n, ed, f"https://joradp.test/{y}/{n}"))
    texts = [  # id, issue, type, numero, sign_date, rang, circulaire
        (1, 1, "loi", "90-11", "1990-04-21", 2, 0), (2, 2, "loi", "91-29", "1991-12-21", 2, 0),
        (3, 3, "ordonnance", "96-21", "1996-07-09", 2, 0), (4, 4, "ordonnance", "97-03", "1997-01-11", 2, 0),
        (5, 5, "decret_legislatif", "94-03", "1994-04-11", 2, 0), (6, 5, "decret_executif", "94-77", "1994-04-09", 3, 0),
        (7, 2, "loi", "91-30", "1991-12-21", 2, 0), (8, 4, "circulaire", "99-1", "1999-03-01", 5, 1),
    ]
    for tid, iss, ttype, num, d, rank, circ in texts:
        c.execute("""INSERT INTO texts(id, issue_id, seq, lang, text_type, text_number, sign_date, norm_rank, title, body,
                     content_sha256, relevance, is_circular, source_url) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (tid, iss, tid, "fr", ttype, num, d, rank, f"{ttype} {num}", "x", "x", "keep", circ, f"https://joradp.test/texte/{tid}"))

    def art(ref, no, versions):
        aid = c.execute("INSERT INTO articles(text_ref, article_no) VALUES (?,?)", (ref, no)).lastrowid
        for lang, content, vfrom, vto, status, src in versions:
            c.execute("""INSERT INTO article_versions(article_id, lang, content, valid_from, valid_to, status, source_text_id)
                         VALUES (?,?,?,?,?,?,?)""", (aid, lang, content, vfrom, vto, status, src))

    L = "loi:90-11"
    art(L, "12", [("fr", FR12_1990, "1990-04-21", "1996-07-10", "remplacee", 1), ("fr", FR12_1996, "1996-07-10", None, "en_vigueur", 3),
                  ("ar", "المادة 12 : يمكن ابرام عقد العمل لمدة محدودة", "1990-04-21", "1996-07-10", "remplacee", None)])
    art(L, "12 bis", [("fr", "Art. 12 bis. — L'inspecteur du travail s'assure que le contrat à durée déterminée est conclu dans les cas de l'article 12.",
                       "1996-07-10", None, "en_vigueur", 3)])
    art(L, "18", [("fr", "Art. 18. — La période d'essai ne peut excéder dix (10) mois, portée à douze (12) mois pour les postes de haute qualification.",
                   "1990-04-21", None, "en_vigueur", 1),
                  ("ar", "المادة 18 : لمدة تجريبية لاتتعدى ستة (06) اشهر كما يمكن ان ترفع الى اثنى عشر (12) شهرا", "1990-04-21", None, "en_vigueur", None)])
    art(L, "22", [("fr", "Art. 22. — La durée légale de travail est fixée à quarante quatre (44) heures par semaine.", "1990-04-21", "1997-03-12", "abrogee", 1),
                  ("ar", "المادة 22 : المدة القانونية للعمل أربع وأربعون (44) ساعة في الاسبوع", "1990-04-21", "1997-03-12", "abrogee", None)])
    art(L, "73", [("fr", "Art. 73. — Le licenciement intervient dans le cas de fautes graves.", "1990-04-21", "1991-12-25", "remplacee", 1),
                  ("fr", "Art. 73. — Le licenciement à caractère disciplinaire intervient dans le cas de fautes graves, selon la procédure du règlement intérieur.",
                   "1991-12-25", None, "en_vigueur", 2)])
    art(L, "73-2", [("fr", "Art. 73-2. — Le licenciement est prononcé dans le respect des procédures : notification écrite et audition du travailleur.",
                     "1991-12-25", None, "en_vigueur", 2)])
    art(L, "73-4", [("fr", "Art. 73-4. — Un licenciement en violation de l'article 73 est présumé abusif.", "1991-12-25", None, "en_vigueur", 2)])
    art(L, "87", [("fr", "Art. 87. — Le salaire national minimum garanti (SNMG) est fixé par décret.", "1990-04-21", None, "en_vigueur", 1)])
    art(L, "87 bis", [("fr", "Art. 87 bis. — Le salaire national minimum garanti comprend le salaire de base, les indemnités et primes de toute nature.",
                       "1994-04-13", None, "en_vigueur", 5)])
    rel = [(2, "modifie", L, "73"), (2, "complete", L, "73-2"), (2, "complete", L, "73-4"), (3, "complete", L, "12"),
           (3, "complete", L, "12 bis"), (4, "abroge", L, "22"), (5, "complete", L, "87 bis")]
    for src, r, tref, tart in rel:
        c.execute("INSERT INTO relations(src_text_id, relation, target_text_ref, target_article) VALUES (?,?,?,?)", (src, r, tref, tart))
    c.commit()
    return c


def write_amendements(path):
    path.write_text(yaml.safe_dump({"textes": [{"ref": "ordonnance:97-03", "renvois": {"22": "art. 2"}}]}), encoding="utf-8")
    return path
