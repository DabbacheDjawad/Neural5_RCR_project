"""Semaine 3 — Versions datées de la loi 90-11 et relations entre textes.

Étapes (rejouables : le script efface d'abord ce qu'il a créé lors d'un passage précédent) :
  1. Corrections manuelles (data/amendements.yaml) : métadonnées du décret législatif 94-03,
     ajout de l'ordonnance 97-02 (ratée par la segmentation).
  2. Découpage en articles des textes modificatifs (91-29, 94-03, 96-21, 97-02, 97-03).
  3. Extraction des opérations (modifie / complète / crée / abroge) -> table relations.
  4. Versions datées dans article_versions : l'ancienne version est fermée (valid_to, status),
     la nouvelle commence à la date d'entrée en vigueur.
  5. Relations « vise » : chaque texte gardé -> textes cités dans ses visas (« Vu la loi n° … »).

Sorties : base SQLite mise à jour, docs/preuves/versions_s03.md (opérations, contrôles, 3 historiques).
Usage : python scripts/build_versions.py
"""
import re
import sqlite3
import sys
import hashlib
from pathlib import Path

import yaml

from jurideazor.amendments import parse_amendments, split_source_articles, norm_num
from jurideazor.config import ROOT, load_config
from jurideazor.versions import version_at, describe

TYPE_RX = {"loi": r"loi", "ordonnance": r"ordonnance", "decret_legislatif": r"décret législatif",
           "decret_executif": r"décret exécutif", "decret_presidentiel": r"décret présidentiel", "decret": r"décret"}
VISA = re.compile(r"Vu\s+(?:la|le|l')\s*(loi|ordonnance|décret\s+législatif|décret\s+exécutif|décret\s+présidentiel|décret)"
                  r"\s*n\W{0,3}\s*(\d{2})\s*[-–]\s*(\d{1,3})", re.I)


def canon_type(s: str) -> str:
    s = s.lower().replace("é", "e").replace(" ", "_")
    return {"decret": "decret"}.get(s, s)


def locate(conn, loc: dict):
    q = """SELECT t.id FROM texts t JOIN issues i ON i.id = t.issue_id
           WHERE i.year=? AND i.number=? AND i.edition=?"""
    args = [loc["year"], loc["number"], loc["edition"]]
    if "text_number" in loc:
        q += " AND t.text_number=?"; args.append(loc["text_number"])
    for part in ([loc["contient"]] if isinstance(loc.get("contient"), str) else loc.get("contient", [])):
        q += " AND t.body LIKE ?"; args.append(f"%{part}%")  # tous les morceaux doivent être présents
    row = conn.execute(q + " ORDER BY length(t.body) DESC LIMIT 1", args).fetchone()
    return row[0] if row else None


def add_from_text(conn, loc: dict, spec: dict) -> int:
    """Ajoute un texte raté par la segmentation, depuis le texte extrait du numéro."""
    raw = (ROOT / spec["fichier"]).read_text(encoding="utf-8")
    start = raw.rfind(spec["debut"])  # la dernière occurrence (la 1re est dans le sommaire)
    end = raw.find(spec["fin"], start)
    end = raw.find("\n\n", end) if end != -1 else len(raw)
    body = raw[start:end].strip()
    issue = conn.execute("SELECT id, url FROM issues WHERE year=? AND number=? AND edition=?",
                         (loc["year"], loc["number"], loc["edition"])).fetchone()
    seq = 900 + int(loc["text_number"].split("-")[1])  # numéro de séquence réservé aux ajouts manuels
    conn.execute("DELETE FROM texts WHERE issue_id=? AND seq=?", (issue[0], seq))
    conn.execute("""INSERT INTO texts (issue_id, seq, lang, text_type, text_number, sign_date, norm_rank, title,
                    body, content_sha256, extraction_method, relevance, relevance_score, relevance_reasons, source_url)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (issue[0], seq, loc["edition"], spec["text_type"], loc["text_number"], spec["sign_date"],
                  spec["norm_rank"], spec["title"], body, hashlib.sha256(body.encode()).hexdigest(),
                  "manuel", "keep", 99.0, "ajout manuel (semaine 3) : texte raté par la segmentation", issue[1]))
    return conn.execute("SELECT id FROM texts WHERE issue_id=? AND seq=?", (issue[0], seq)).fetchone()[0]


def latest_versions(conn, art_id):
    return conn.execute("""SELECT id, lang, content, valid_from FROM article_versions
                           WHERE article_id=? AND valid_to IS NULL AND status='en_vigueur'""", (art_id,)).fetchall()


def ensure_article(conn, text_ref, no, parent=None):
    conn.execute("INSERT OR IGNORE INTO articles (text_ref, article_no, parent_path) VALUES (?,?,?)",
                 (text_ref, no, parent))
    return conn.execute("SELECT id FROM articles WHERE text_ref=? AND article_no=?", (text_ref, no)).fetchone()[0]


def main():
    cfg = load_config()
    conf = yaml.safe_load((ROOT / "data" / "amendements.yaml").read_text(encoding="utf-8"))
    law_ref, law = conf["loi_ref"], conf["loi_cible"]
    conn = sqlite3.connect(cfg["paths"]["db"])
    conn.execute("PRAGMA foreign_keys = ON")
    log, warn = [], []

    with conn:
        # ---- 0. Remise à zéro de ce que ce script a produit
        refs = [t["ref"] for t in conf["textes"]]
        conn.execute(f"DELETE FROM articles WHERE text_ref IN ({','.join('?' * len(refs))})", refs)
        conn.execute("DELETE FROM relations")
        conn.execute("""DELETE FROM article_versions WHERE article_id IN
                        (SELECT id FROM articles WHERE text_ref=?) AND valid_from > '1990-04-21'""", (law_ref,))
        conn.execute("""UPDATE article_versions SET valid_to=NULL, status='en_vigueur' WHERE article_id IN
                        (SELECT id FROM articles WHERE text_ref=?)""", (law_ref,))
        conn.execute("""DELETE FROM articles WHERE text_ref=? AND id NOT IN
                        (SELECT DISTINCT article_id FROM article_versions)""", (law_ref,))

        # ---- 1. Localiser / corriger / ajouter les textes modificatifs
        texts = []
        for t in conf["textes"]:
            if "ajouter_depuis_texte" in t:
                tid = add_from_text(conn, t["localiser"], t["ajouter_depuis_texte"])
                log.append(f"- {t['ref']} : ajouté depuis {t['ajouter_depuis_texte']['fichier']} (texte n° {tid})")
            else:
                tid = locate(conn, t["localiser"])
            if tid is None:
                warn.append(f"{t['ref']} introuvable dans la base"); continue
            if "corriger" in t:
                sets = ", ".join(f"{k}=?" for k in t["corriger"])
                conn.execute(f"UPDATE texts SET {sets}, relevance='keep' WHERE id=?", [*t["corriger"].values(), tid])
                log.append(f"- {t['ref']} : métadonnées corrigées (texte n° {tid})")
            body = conn.execute("SELECT body FROM texts WHERE id=?", (tid,)).fetchone()[0]
            texts.append({**t, "id": tid, "body": body})
        texts.sort(key=lambda x: x["entree_en_vigueur"])

        # ---- 2. Découpage en articles des textes modificatifs
        n_src_art = 0
        for t in texts:
            for no, chunk in split_source_articles(t["body"]):
                aid = ensure_article(conn, t["ref"], no)
                conn.execute("""INSERT OR REPLACE INTO article_versions (article_id, lang, content, valid_from, status,
                                source_text_id) VALUES (?,?,?,?, 'en_vigueur', ?)""",
                             (aid, "fr", re.sub(r"\s+", " ", chunk).strip(), t["entree_en_vigueur"], t["id"]))
                n_src_art += 1

        # ---- 3 + 4. Opérations -> relations + versions
        manual = {}
        for m in conf.get("operations_manuelles", []):
            manual.setdefault(m["texte"], []).append(m)
        ops_table = []
        for t in texts:
            ops = parse_amendments(t["body"], law)
            from jurideazor.amendments import Operation
            for m in manual.get(t["ref"], []):
                ops.append(Operation(m["article_source"], m["action"], norm_num(m["cible"]),
                                     m.get("texte_introduit", ""), "opération manuelle",
                                     [] if m.get("verifie") else ["manuelle, à vérifier sur le PDF"]))
            date = t["entree_en_vigueur"]
            for op in ops:
                rel = {"cree": "complete"}.get(op.action, op.action)
                conn.execute("""INSERT OR IGNORE INTO relations (src_text_id, relation, target_text_ref, target_article)
                                VALUES (?,?,?,?)""", (t["id"], rel, law_ref, op.target))
                aid = ensure_article(conn, law_ref, op.target)
                current = latest_versions(conn, aid)
                if op.action in ("modifie", "complete", "abroge"):
                    if not current and op.action != "complete":
                        op.notes.append("aucune version en vigueur à fermer (article absent du découpage ?)")
                    for vid, lang, content, vfrom in current:
                        conn.execute("UPDATE article_versions SET valid_to=?, status=? WHERE id=?",
                                     (date, "abrogee" if op.action == "abroge" else "remplacee", vid))
                if op.action == "abroge":
                    renvoi = t.get("renvois", {}).get(op.target)
                    if renvoi:
                        op.notes.append(f"règle reprise dans {t['ref']} {renvoi}")
                else:
                    old_fr = next((c for vid, lang, c, vf in current if lang == "fr"), "")
                    if op.action == "complete" and old_fr:
                        add = op.new_text or f"[{t['ref']} art. {op.source_article} : changement de terme]"
                        new = f"{old_fr} [Complété par {t['ref']} (art. {op.source_article}) :] {add}"
                    else:
                        new = op.new_text or f"[Texte non extrait : voir {t['ref']} art. {op.source_article}]"
                        if not op.new_text:
                            op.notes.append("texte de la nouvelle version non extrait")
                    conn.execute("""INSERT OR REPLACE INTO article_versions (article_id, lang, content, valid_from,
                                    status, source_text_id) VALUES (?, 'fr', ?, ?, 'en_vigueur', ?)""",
                                 (aid, new, date, t["id"]))
                ops_table.append((t["ref"], date, op))

        # ---- 5. Relations « vise » (visas) pour tous les textes gardés
        n_vise = 0
        for tid, body in conn.execute("SELECT id, body FROM texts WHERE relevance='keep' AND lang='fr'").fetchall():
            for typ, aa, nn in set(VISA.findall(body)):
                ref = f"{canon_type(typ)}:{aa}-{int(nn):02d}"
                conn.execute("""INSERT OR IGNORE INTO relations (src_text_id, relation, target_text_ref, target_article)
                                VALUES (?, 'vise', ?, NULL)""", (tid, ref))
                n_vise += 1

    # ---- Rapport de preuve
    counts = dict(conn.execute("SELECT relation, count(*) FROM relations GROUP BY relation").fetchall())
    md = ["# Semaine 3 : versions datées de la loi 90-11 et relations entre textes\n",
          "Généré par `python scripts/build_versions.py` (données : `data/amendements.yaml`).\n",
          "## Textes modificatifs traités\n",
          "| Texte | Entrée en vigueur | Opérations extraites |", "|---|---|---|"]
    for t in texts:
        n = sum(1 for r, d, o in ops_table if r == t["ref"])
        md.append(f"| {t['ref']} | {t['entree_en_vigueur']} | {n} |")
    md += ["", *log, "", f"Articles des textes modificatifs découpés : **{n_src_art}**.",
           f"Relations : " + ", ".join(f"**{v}** {k}" for k, v in sorted(counts.items())) + ".", "",
           "## Opérations (modifie / complète / crée / abroge) sur la loi 90-11\n",
           "| Texte | Art. source | Action | Article 90-11 | Remarques |", "|---|---|---|---|---|"]
    for ref, d, op in ops_table:
        md.append(f"| {ref} | {op.source_article} | {op.action} | {op.target} | {'; '.join(op.notes)} |")
    md += ["", "## Contrôles (critères du cahier des charges)\n"]
    checks = [("12", "1993-01-01"), ("12", "2000-01-01"), ("73", "1990-06-01"), ("73", "1995-01-01"),
              ("22", "1995-01-01"), ("22", "2000-01-01"), ("87 bis", "1993-01-01"), ("87 bis", "2000-01-01")]
    for no, d in checks:
        md.append(f"- {describe(version_at(conn, law_ref, no, d))}")
    md += ["", "## Historique complet de 3 articles réellement modifiés\n"]
    for no in ("12", "73", "22"):
        md.append(f"### Article {no}\n\n| Du | Au | Statut | Source | Début du texte |\n|---|---|---|---|---|")
        for v in version_at(conn, law_ref, no)["historique"]:
            src = f"{v['source_type']} {v['source_number']}" if v["source_number"] else "-"
            md.append(f"| {v['valid_from']} | {v['valid_to'] or '…'} | {v['status']} | {src} | "
                      f"{v['content'][:90].replace('|', '/')}… |")
        md.append("")
    if warn or conf.get("a_verifier"):
        md += ["## Points à vérifier\n", *[f"- {w}" for w in warn], *[f"- {w}" for w in conf.get("a_verifier", [])]]
    out = ROOT / "docs" / "preuves" / "versions_s03.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    sys.stdout.buffer.write(("\n".join(md) + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
