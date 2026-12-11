"""Outils de test de la semaine 5 : même mini-corpus que la semaine 4 + faux modèle qui enregistre ses appels."""
import datetime as dt
from pathlib import Path

from jurideazor.reasoning.legal import LegalKB
from jurideazor.reasoning.rag import RagPipeline
from jurideazor.reasoning.retrieve import Retriever
from week4_fixtures import make_db, write_amendements

TODAY = dt.date(2026, 12, 7)
P22 = "Art. 22. — La durée légale de travail est fixée à quarante quatre (44) heures par semaine."
P97 = "Art. 2. — La durée légale hebdomadaire de travail est fixée à quarante (40) heures par semaine."
PASSAGES = [
    {"pid": "p22", "text_ref": "loi:90-11", "lang": "fr", "article_no": "22", "content": P22, "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p97", "text_ref": "ordonnance:97-03", "lang": "fr", "article_no": "2", "content": P97, "source_url": "https://j/97-03", "date": "1997-01-11"},
    {"pid": "p12", "text_ref": "loi:90-11", "lang": "fr", "article_no": "12", "content": "Art. 12. — Le contrat de travail peut être conclu pour une durée déterminée dans les cas prévus.", "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p18", "text_ref": "loi:90-11", "lang": "fr", "article_no": "18", "content": "Art. 18. — La période d'essai ne peut excéder dix (10) mois, portée à douze (12) mois pour les postes de haute qualification.", "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p33", "text_ref": "loi:90-11", "lang": "fr", "article_no": "33", "content": "Art. 33. — Le jour de repos hebdomadaire est fixé au vendredi.", "source_url": "https://j/90-11", "date": "1990-04-21"},
]


class FakeLLM:
    def __init__(self, reply="x"):
        self.reply, self.calls, self.stats = reply, [], {"api_calls": 0, "cache_hits": 0}

    def generate(self, prompt, system="", use_cache=True):
        self.calls.append((system, prompt))
        self.stats["api_calls"] += 1
        return self.reply(prompt) if callable(self.reply) else self.reply


A31 = ("Art. 31. — Le recours aux heures supplémentaires doit répondre à une nécessité absolue de service. L'employeur peut requérir tout travailleur "
       "pour effectuer des heures supplémentaires au-delà de la durée légale de travail sans que ces heures n'excèdent 20 % de ladite durée légale.")
A41 = ("Art. 41. — Le congé rémunéré est calculé à raison de deux jours et demi par mois de travail sans que la durée globale ne puisse excéder "
       "trente jours calendaires par année de travail.")


PASSAGES = PASSAGES + [
    {"pid": "p31", "text_ref": "loi:90-11", "lang": "fr", "article_no": "31", "content": A31, "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p41", "text_ref": "loi:90-11", "lang": "fr", "article_no": "41", "content": A41, "source_url": "https://j/90-11", "date": "1990-04-21"},
]


def make_kb(tmp_path: Path, with_31_41: bool = True) -> LegalKB:
    conn = make_db()
    if with_31_41:
        for no, content in (("31", A31), ("41", A41)):
            aid = conn.execute("INSERT INTO articles(text_ref, article_no) VALUES ('loi:90-11', ?)", (no,)).lastrowid
            conn.execute("""INSERT INTO article_versions(article_id, lang, content, valid_from, valid_to, status, source_text_id)
                            VALUES (?, 'fr', ?, '1990-04-21', NULL, 'en_vigueur', 1)""", (aid, content))
    return LegalKB(conn, write_amendements(tmp_path / "am.yaml"))


def make_pipeline(kb, mode="regles", reply="x", passages=PASSAGES, **kw):
    llm = FakeLLM(reply)
    return RagPipeline(Retriever(passages), llm, kb, mode, seuil_dense=None, today=TODAY, **kw), llm
