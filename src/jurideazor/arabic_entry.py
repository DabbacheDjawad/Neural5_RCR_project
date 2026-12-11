"""Arabe, semaine 4 : articles manquants de l'extraction automatique, saisie manuelle sourcée, taux d'erreur de l'OCR.

Règles de l'enseignant (retour du 28/11/2026) :
  * un article arabe peut être saisi à la main, MAIS avec preuve de provenance : page du JO n° 17/1990 notée, marqué « saisie manuelle »,
    relu par un AUTRE membre, gardé SÉPARÉ de l'extraction automatique (fichier data/articles/90-11_ar_manuel.jsonl) ;
  * jamais reconstitué de mémoire ni en traduisant le français (les éditions FR et AR de l'art. 18 diffèrent déjà) ;
  * article illisible -> statut « source_illisible » : le système doit dire qu'il ne le trouve pas ;
  * deux chiffres rapportés : automatique (145/158) et total avec saisie manuelle ; jamais « 158/158 » présenté comme un résultat de l'OCR.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

import yaml

LAW = "90-11"
AR_PDF = "https://www.joradp.dz/FTP/jo-arabe/1990/A1990017.pdf"
AR_TEXT = Path("data/text/ar/1990/A1990017.txt")
YAML_PATH = Path("data/saisie_manuelle_ar.yaml")
OUT_JSONL = Path("data/articles/90-11_ar_manuel.jsonl")
STATUTS = ("a_saisir", "saisie_manuelle", "source_illisible")
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


# ------------------------------------------------------------------ articles automatiques
def load_articles(root: Path) -> tuple[dict, dict]:
    fr, ar = {}, {}
    for l in open(root / f"data/articles/{LAW}.jsonl", encoding="utf-8"):
        r = json.loads(l)
        (fr if r["lang"] == "fr" else ar)[r["article_no"]] = r
    return fr, ar


def numbered(d: dict) -> set[int]:
    return {int(n) for n in d if n.isdigit()}


def total_articles(fr: dict, ar: dict) -> int:
    return max(numbered(fr) | numbered(ar))


def missing_ar(fr: dict, ar: dict) -> list[int]:
    return [n for n in range(1, total_articles(fr, ar) + 1) if n not in numbered(ar)]


def missing_fr(fr: dict, ar: dict) -> list[int]:
    return [n for n in range(1, total_articles(fr, ar) + 1) if n not in numbered(fr)]


def locate(text: str, present: set[int]) -> dict[int, tuple[int, int]]:
    """n -> (position, page du PDF) de « المادة n : » dans le texte OCR (pages marquées <<<PAGE k>>>)."""
    marks = [(m.start(), int(m.group(1))) for m in re.finditer(r"<<<PAGE (\d+)>>>", text)]

    def page_at(pos: int) -> int:
        p = 0
        for s, n in marks:
            if s <= pos:
                p = n
        return p
    out = {}
    for n in present:
        m = re.search(rf"(?:المادة|المـادة|المــادة)\s*{n}\s*[:：.\-—]", text)
        if m:
            out[n] = (m.start(), page_at(m.start()))
    return out


def neighbours(n: int, located: dict[int, tuple[int, int]]) -> dict:
    prev = max((k for k in located if k < n), default=None)
    nxt = min((k for k in located if k > n), default=None)
    return {"avant": prev, "apres": nxt, "page_avant": located[prev][1] if prev else None, "page_apres": located[nxt][1] if nxt else None,
            "pos_apres": located[nxt][0] if nxt else None}


def jo_page_estimate(pdf_page: int | None) -> int | None:
    """Page imprimée du JO ≈ page du PDF + 560 (déduit de docs/preuves/verification_pdf.md : art. 9 et 18 = PDF p. 4 = p. 564). À CONFIRMER."""
    return None if pdf_page is None else pdf_page + 560


# ------------------------------------------------------------------ saisie manuelle
def template_entries(missing: list[int]) -> list[dict]:
    return [{"article": str(n), "statut": "a_saisir", "page_jo": None, "saisi_par": None, "relu_par": None, "date_saisie": None,
             "texte": None, "remarque": None} for n in missing]


def load_entries(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("articles", [])


def is_placeholder(name: str) -> bool:
    """Semaine 5 : « NOM_DU_BINOME », « à remplir », « ... » ne sont pas une relecture. (Constaté en semaine 4 : la validation les acceptait.)"""
    n = name.strip()
    return (not re.search(r"[A-Za-zÀ-ÿ\u0600-\u06ff]{2,}", n)) or bool(re.fullmatch(r"[A-Z0-9_ ]{5,}", n)) or \
        n.lower() in {"a remplir", "à remplir", "todo", "tbd", "xxx", "nom", "binome", "binôme", "?"}


def validate_entries(entries: list[dict]) -> list[str]:
    errs = []
    seen = set()
    for e in entries:
        a = str(e.get("article"))
        if a in seen:
            errs.append(f"art. {a} : saisi deux fois")
        seen.add(a)
        st = e.get("statut")
        if st not in STATUTS:
            errs.append(f"art. {a} : statut « {st} » inconnu (attendu : {', '.join(STATUTS)})")
            continue
        if st == "saisie_manuelle":
            for k in ("page_jo", "saisi_par", "relu_par", "date_saisie", "texte"):
                if not e.get(k):
                    errs.append(f"art. {a} : « {k} » est obligatoire pour une saisie manuelle")
            for k in ("saisi_par", "relu_par"):
                if e.get(k) and is_placeholder(str(e[k])):
                    errs.append(f"art. {a} : « {k} » contient encore un texte à remplir ({e[k]}) : écrire le NOM de la personne qui a relu sur le PDF")
            if e.get("saisi_par") and e.get("relu_par") and str(e["saisi_par"]).strip().lower() == str(e["relu_par"]).strip().lower():
                errs.append(f"art. {a} : la relecture doit être faite par une AUTRE personne que le saisisseur")
            t = digits(e.get("texte") or "")
            if t and not re.match(rf"\s*(?:المادة|المـادة)\s*{re.escape(a)}\b", t):
                errs.append(f"art. {a} : le texte doit commencer par « المادة {a} » (recopié du PDF)")
        if st == "source_illisible":
            if not e.get("remarque"):
                errs.append(f"art. {a} : « remarque » obligatoire (expliquer pourquoi la page est illisible)")
            if not e.get("saisi_par"):
                errs.append(f"art. {a} : « saisi_par » obligatoire (qui a constaté que la source est illisible)")
            if e.get("texte"):
                errs.append(f"art. {a} : un article « source_illisible » ne doit pas avoir de texte")
    return errs


def digits(s: str) -> str:
    return s.translate(AR_DIGITS)


def export_manual(root: Path, entries: list[dict], fr: dict) -> int:
    rows = []
    for e in entries:
        if e.get("statut") != "saisie_manuelle":
            continue
        a = str(e["article"])
        rows.append({"id": f"{LAW}:ar:{a}", "loi": LAW, "lang": "ar", "article_no": a, "parent_path": (fr.get(a) or {}).get("parent_path", ""),
                     "valid_from": "1990-04-21", "source_url": AR_PDF, "content": e["texte"].strip(),
                     "provenance": "saisie_manuelle", "page_jo": e["page_jo"], "saisi_par": e["saisi_par"], "relu_par": e["relu_par"],
                     "date_saisie": str(e["date_saisie"])})
    out = root / OUT_JSONL
    if rows:
        out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    elif out.exists():
        out.unlink()
    return len(rows)


# ------------------------------------------------------------------ taux d'erreur de l'OCR
def normalize(text: str) -> str:
    """Comparaison tolérante : sans voyelles brèves ni tatweel ni marques d'écriture, chiffres 0-9, ة/ه, أإآ/ا, ى/ي unifiés."""
    t = unicodedata.normalize("NFKC", digits(text))
    t = re.sub(r"[\u064B-\u065F\u0670\u0640\u200e\u200f\u202a-\u202e]", "", t)
    return t.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي"}))


def levenshtein(a, b) -> int:
    try:
        from rapidfuzz.distance import Levenshtein as L  # type: ignore
        return L.distance(a, b)
    except Exception:  # noqa: BLE001 : repli en Python pur
        if len(a) < len(b):
            a, b = b, a
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i]
            for j, cb in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            prev = cur
        return prev[-1]


def _letters(t: str) -> str:
    return re.sub(r"[^\w]", "", normalize(t))


def _numbers(t: str) -> list[str]:
    return re.findall(r"\d+", normalize(t))


def error_rates(ocr: str, truth: str) -> dict:
    """CER (caractères, sans espaces ni ponctuation), WER (mots), taux d'erreur sur les NOMBRES et nombres à chiffres inversés."""
    from difflib import SequenceMatcher
    a, b = _letters(ocr), _letters(truth)
    wa, wb = normalize(ocr).split(), normalize(truth).split()
    na, nb = _numbers(ocr), _numbers(truth)
    inverted = 0
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, nb, na, autojunk=False).get_opcodes():
        if tag == "replace":
            for x, y in zip(nb[i1:i2], na[j1:j2]):
                if len(x) > 1 and x != y and x[::-1] == y:
                    inverted += 1
    return {"chars_verite": len(b), "cer": levenshtein(a, b) / max(1, len(b)), "mots_verite": len(wb), "wer": levenshtein(wa, wb) / max(1, len(wb)),
            "nombres_verite": len(nb), "nombres_ocr": len(na), "der": levenshtein(na, nb) / max(1, len(nb)),
            "nombres_exacts": len(set(nb) & set(na)) if nb else 0, "chiffres_inverses": inverted}


def page_text(root: Path, page: int, path: Path | None = None) -> str:
    txt = (root / (path or AR_TEXT)).read_text(encoding="utf-8")
    parts = re.split(r"<<<PAGE (\d+)>>>", txt)
    for i in range(1, len(parts), 2):
        if int(parts[i]) == page:
            return parts[i + 1]
    raise ValueError(f"page {page} absente de {path or AR_TEXT}")

# ------------------------------------------------------------------ semaine 5 : la base doit contenir le texte saisi à la main
def manual_rows(root: Path) -> list[dict]:
    path = root / OUT_JSONL
    return [json.loads(l) for l in open(path, encoding="utf-8")] if path.exists() else []


def db_differences(conn, rows: list[dict]) -> list[tuple[str, str]]:
    """Articles saisis à la main dont le texte arabe de la BASE n'est pas celui du fichier manuel : [(n°, « absent » | « différent »)].
    Constaté en semaine 5 : l'export (data/articles/90-11_ar_manuel.jsonl) alimentait l'index mais pas la base ; les règles de versions, les
    fiches sources et l'audit lisaient donc l'ancien texte OCR (art. 16 tronqué, art. 100 = contenu d'un autre article)."""
    out = []
    for r in rows:
        got = conn.execute("""SELECT v.content FROM articles a JOIN article_versions v ON v.article_id = a.id
                              WHERE a.text_ref = 'loi:90-11' AND a.article_no = ? AND v.lang = 'ar' AND v.valid_to IS NULL""", (str(r["article_no"]),)).fetchone()
        if got is None:
            out.append((str(r["article_no"]), "absent"))
        elif re.sub(r"\s+", " ", got[0]).strip() != re.sub(r"\s+", " ", r["content"]).strip():
            out.append((str(r["article_no"]), "différent"))
    return out


def sync_manual_to_db(conn, rows: list[dict]) -> tuple[int, int]:
    """Met le texte saisi à la main dans la base (même ligne article_versions, provenance inchangée). Idempotent. Retourne (mis à jour, déjà à jour)."""
    todo = {n for n, _ in db_differences(conn, rows)}
    done = 0
    for r in rows:
        if str(r["article_no"]) in todo:
            cur = conn.execute("""UPDATE article_versions SET content = ? WHERE lang = 'ar' AND valid_to IS NULL AND article_id =
                                  (SELECT id FROM articles WHERE text_ref = 'loi:90-11' AND article_no = ?)""", (r["content"], str(r["article_no"])))
            done += cur.rowcount
    conn.commit()
    return done, len(rows) - len(todo)
