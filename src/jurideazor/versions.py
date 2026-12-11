"""Versions d'un article dans le temps (brique 3 du cahier des charges).

version_at(conn, "loi:90-11", "12", "1993-01-01") renvoie la version en vigueur à cette date,
avec l'historique complet et l'information « remplacée depuis » / « abrogée par ».

Règles appliquées :
  - une version s'applique sur [valid_from, valid_to[ ; valid_to NULL = toujours en vigueur ;
  - question sans date -> version actuelle (date du jour) ;
  - un article abrogé n'est JAMAIS présenté comme actuel : on renvoie status='abrogee' et le texte abrogeant.
"""
from __future__ import annotations

import datetime as dt
import sqlite3


def history(conn: sqlite3.Connection, text_ref: str, article_no: str, lang: str = "fr") -> list[dict]:
    rows = conn.execute(
        """SELECT v.id, v.lang, v.content, v.valid_from, v.valid_to, v.status, v.source_text_id,
                  t.text_type, t.text_number, t.source_url
           FROM article_versions v JOIN articles a ON a.id = v.article_id
           LEFT JOIN texts t ON t.id = v.source_text_id
           WHERE a.text_ref = ? AND a.article_no = ? AND v.lang = ?
           ORDER BY v.valid_from""", (text_ref, article_no, lang)).fetchall()
    cols = ["id", "lang", "content", "valid_from", "valid_to", "status", "source_text_id",
            "source_type", "source_number", "source_url"]
    return [dict(zip(cols, r)) for r in rows]


def who_changed(conn: sqlite3.Connection, text_ref: str, article_no: str) -> list[dict]:
    """Relations (modifie / complete / abroge) qui visent cet article, dans l'ordre chronologique."""
    rows = conn.execute(
        """SELECT r.relation, t.text_type, t.text_number, t.sign_date, t.id
           FROM relations r JOIN texts t ON t.id = r.src_text_id
           WHERE r.target_text_ref = ? AND r.target_article = ?
           ORDER BY t.sign_date""", (text_ref, article_no)).fetchall()
    return [{"relation": r[0], "texte": f"{r[1]}:{r[2]}", "date": r[3], "text_id": r[4]} for r in rows]


def version_at(conn: sqlite3.Connection, text_ref: str, article_no: str,
               date: str | None = None, lang: str = "fr") -> dict:
    """Version applicable à `date` (ISO). Résultat :
    {article, date, status: en_vigueur|remplacee|abrogee|inexistant, version, remplacee_depuis, abroge_par, historique}
    """
    date = date or dt.date.today().isoformat()
    hist = history(conn, text_ref, article_no, lang)
    res = {"article": f"{text_ref} art. {article_no}", "date": date, "lang": lang, "historique": hist,
           "version": None, "status": "inexistant", "remplacee_depuis": None, "abroge_par": None,
           "modifications": who_changed(conn, text_ref, article_no)}
    for v in hist:
        if v["valid_from"] and v["valid_from"] > date:
            continue
        if v["valid_to"] is None or date < v["valid_to"]:
            res["version"], res["status"] = v, "en_vigueur"
            later = [w for w in hist if w["valid_from"] and w["valid_from"] > v["valid_from"]]
            if later:  # en vigueur à cette date, mais remplacée depuis
                res["remplacee_depuis"] = later[0]["valid_from"]
            break
        if v["status"] == "abrogee" and v["valid_to"] <= date:
            res["status"], res["version"] = "abrogee", v
            ab = [m for m in res["modifications"] if m["relation"] == "abroge"]
            res["abroge_par"] = ab[-1] if ab else None
    return res


def describe(res: dict) -> str:
    """Résumé lisible (utilisé par scripts/article_at.py et, plus tard, par l'assistant)."""
    a, d = res["article"], res["date"]
    if res["status"] == "inexistant":
        return f"{a} : aucune version en vigueur au {d} dans le corpus."
    v = res["version"]
    src = f"{v['source_type']} {v['source_number']}" if v.get("source_number") else "?"
    if res["status"] == "abrogee":
        ab = res["abroge_par"]
        par = f" par {ab['texte']}" if ab else ""
        return f"{a} : ABROGÉ{par} depuis le {v['valid_to']} (n'est plus en vigueur au {d})."
    txt = f"{a} au {d} : version en vigueur depuis le {v['valid_from']} (source : {src})."
    if res["remplacee_depuis"]:
        txt += f" ⚠ Cette version a été remplacée le {res['remplacee_depuis']}."
    return txt
