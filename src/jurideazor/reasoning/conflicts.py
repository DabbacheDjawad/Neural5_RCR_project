"""Semaine 5 : gérer les versions ET les conflits.

Deux niveaux :

1. Conflits dans UNE réponse (find_conflicts) : les passages donnés au modèle se contredisent-ils ?
   - valeurs      deux articles en vigueur donnent des valeurs différentes pour la même chose (44 h / 40 h) ;
   - fr_ar        les éditions française et arabe d'un même article ne donnent pas les mêmes nombres (art. 18).
   Résolution, dans cet ordre, en disant toujours le principe appliqué :
     1. norme supérieure (hiérarchie des normes : rang le plus petit) ;
     2. à rang égal, texte postérieur (celui dont la date d'effet est la plus récente) ;
     3. sinon : NON RÉSOLU. On affiche les deux, on baisse la confiance, on ne choisit pas en silence.
   Une circulaire (rang 5, « interprétation de l'administration ») ne l'emporte jamais sur un texte de rang supérieur.
   Un texte et son texte modificatif (la loi 90-11 et l'ordonnance qui la modifie) ne sont pas en conflit : ce sont des
   VERSIONS, déjà traitées par les règles R1..R5 (version en vigueur à la date de la question).
   Limite assumée : « lex specialis » (la règle spéciale déroge à la règle générale) n'est PAS implémentée.

2. Contrôle de cohérence de la base (audit_corpus) : intervalles de validité qui se chevauchent, trous, statuts incohérents,
   relations vers un article inconnu, abrogation sans version « abrogée », divergences FR/AR, opérations « à vérifier ».
   Sert de test de santé après chaque mise à jour du corpus (scripts/audit_conflits.py).
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from jurideazor.ontology import concepts_of
from jurideazor.reasoning.facts import FAR_PAST, OPEN_END, numerals_signature
from jurideazor.reasoning.rules import incompatibles
from jurideazor.reasoning.numbers import NUMBER_WORDS, values_by_unit
from jurideazor.reasoning.refs import ContextItem, canon_no, digits_ascii, label
from jurideazor.reasoning.retrieve import tokenize

KeyT = tuple[str, str | None]

MIN_CONTEXT = 4     # mots communs (hors nombres et unités) que doivent partager les deux phrases pour parler de la MÊME grandeur
_SKIP = {w for w in ("heure", "jour", "mois", "annee", "semaine", "pour", "cent")}


def _sentence_quantities(content: str) -> list[tuple[dict[str, set[float]], set[str]]]:
    """[(valeurs par unité dans la phrase, mots de la phrase)] pour chaque phrase qui contient une quantité chiffrée.
    Deux nombres ne se contredisent que s'ils mesurent la même chose : on exige donc des phrases comparables (MIN_CONTEXT mots communs).
    Sans cela, « 2,5 jours de congé par mois » (art. 41) et « quinze jours ouvrables » (art. 44) seraient pris pour une contradiction."""
    out = []
    for sent in re.split(r"(?<=[.;:])\s+|\n", re.sub(r"\s+", " ", content or "")):
        vals = values_by_unit(sent)
        if vals:
            words = {w for w in tokenize(re.sub(rf"\b{NUMBER_WORDS}\b|\d+", " ", digits_ascii(sent), flags=re.I), 5) if w not in _SKIP and not w.isdigit()}
            out.append((vals, words))
    return out


@dataclass
class Conflict:
    kind: str                       # valeurs | fr_ar
    keys: list[KeyT]
    detail: str
    principle: str = ""             # hiérarchie des normes | postériorité | aucun texte trouvé
    winner: KeyT | None = None
    resolved: bool = False
    penalty: int = 0                # 0 = sans effet sur la confiance ; 1 = confiance réduite
    proof: list[str] = field(default_factory=list)

    def note(self) -> str:
        """Phrase donnée au modèle (et affichée à l'utilisateur)."""
        if self.resolved and self.winner:
            return f"CONFLIT {self.detail} → {label(*self.winner)} l'emporte ({self.principle}) ; mentionner l'autre valeur comme écartée"
        return f"CONFLIT NON RÉSOLU {self.detail} → {self.principle}"

    def as_dict(self) -> dict:
        return {"kind": self.kind, "keys": [label(*k) for k in self.keys], "detail": self.detail, "principle": self.principle,
                "winner": label(*self.winner) if self.winner else None, "resolved": self.resolved, "penalty": self.penalty,
                "proof": self.proof}


def _fmt(vals: Iterable[float]) -> str:
    return " / ".join(f"{v:g}" for v in sorted(vals))


def find_conflicts(items: list[ContextItem], texts: dict[str, tuple], links: set[tuple[str, str]] | None = None,
                   date_ref: str = "") -> list[Conflict]:
    """texts : ref -> fait « texte » (ref, type, numéro, date d'effet, rang, circulaire) ; links : {(texte modifiant, texte modifié)}."""
    links = links or set()
    out: list[Conflict] = []
    live = [it for it in items if it.etat != "abrogee"]
    info = [(it, set(concepts_of(it.content or "")), _sentence_quantities(it.content or "")) for it in live]

    # --- 1. valeurs différentes pour la même grandeur entre deux articles de textes différents
    for i in range(len(info)):
        for j in range(i + 1, len(info)):
            a, ca, sa = info[i]
            b, cb, sb = info[j]
            if a.ref == b.ref or (a.ref, b.ref) in links or (b.ref, a.ref) in links:
                continue                                    # même texte ou texte + son modificatif : versions, pas conflit
            shared = ca & cb
            if not shared:
                continue
            found = None
            for va, wa in sa:
                for vb, wb in sb:
                    common = wa & wb
                    if len(common) < MIN_CONTEXT:
                        continue
                    for u in sorted(va.keys() & vb.keys()):
                        if va[u] and vb[u] and not (va[u] & vb[u]):
                            found = (u, va[u], vb[u], sorted(common))
                            break
                    if found:
                        break
                if found:
                    break
            if not found:
                continue
            u, xa, xb, common = found
            theme = sorted(shared)[0]
            detail = f"sur « {theme} » : {label(a.ref, a.no)} donne {_fmt(xa)} {u}, {label(b.ref, b.no)} donne {_fmt(xb)} {u}"
            c = Conflict("valeurs", [a.key, b.key], detail)
            ta, tb = texts.get(a.ref), texts.get(b.ref)
            ra, rb = (ta[5] if ta else 9), (tb[5] if tb else 9)
            da, db = (ta[4] if ta else ""), (tb[4] if tb else "")
            c.proof.append(f"phrases comparables : {len(common)} mots communs ({', '.join(common[:6])})")
            c.proof.append(f"rang {label(a.ref)} = {ra}, rang {label(b.ref)} = {rb}; date d'effet {da or '?'} / {db or '?'}")
            if ra != rb:
                win = a if ra < rb else b
                c.winner, c.resolved, c.principle = win.key, True, "hiérarchie des normes : la norme de rang supérieur l'emporte"
            elif da and db and da != db and max(da, db) <= (date_ref or "9999-12-31"):
                win = a if da > db else b
                c.winner, c.resolved, c.principle = win.key, True, "postériorité : à rang égal, le texte le plus récent l'emporte (lex posterior)"
            else:
                c.principle = "aucune règle de la base ne tranche (même rang, dates non comparables) : afficher les deux valeurs, confiance réduite"
                c.penalty = 1
            out.append(c)
            a.flags.append("conflit_valeurs")
            b.flags.append("conflit_valeurs")

    # --- 2. divergence FR / AR : déjà détectée par la règle R11, on la range avec les autres conflits
    for it in live:
        if "divergence_fr_ar" in it.flags:
            out.append(Conflict("fr_ar", [it.key], f"les éditions FR et AR de {label(it.ref, it.no)} donnent des nombres différents",
                                "aucun texte réglant ce désaccord n'a été trouvé (absence de preuve, pas un fait établi) : "
                                "afficher les deux éditions, confiance réduite", None, False, 1,
                                ["édition arabe = référence d'AFFICHAGE (édition originale du JO), pas règle de décision (docs/edition_reference.md)"]))
    return out


# ============================================================ audit de la base
def links_from_facts(static_facts: Iterable[tuple]) -> set[tuple[str, str]]:
    """Paires (texte modifiant, texte modifié) tirées des faits modifie / complete / abroge / repris_dans de LegalKB."""
    pairs: set[tuple[str, str]] = set()
    for f in static_facts:
        if f[0] in ("modifie", "complete", "abroge"):
            pairs.add((f[1], f[2]))
        elif f[0] == "repris_dans" and len(f) >= 5:
            pairs.add((f[3], f[1]))
    return pairs


@dataclass
class AuditFinding:
    check: str
    severity: str            # erreur | alerte | info
    where: str
    detail: str


def _versions(conn) -> list[sqlite3.Row]:
    conn.row_factory = sqlite3.Row
    return conn.execute("""SELECT a.text_ref, a.article_no, v.id, v.lang, v.valid_from, v.valid_to, v.status, v.content
                           FROM articles a JOIN article_versions v ON v.article_id = a.id
                           ORDER BY a.text_ref, a.article_no, v.lang, v.valid_from""").fetchall()


def audit_corpus(conn: sqlite3.Connection, amendements_path: str | Path | None = None) -> list[AuditFinding]:
    """Contrôles de cohérence : chaque ligne du rapport est une anomalie à corriger ou à expliquer."""
    out: list[AuditFinding] = []
    rows = _versions(conn)
    by_art: dict[tuple, list[sqlite3.Row]] = {}
    for r in rows:
        by_art.setdefault((r["text_ref"], canon_no(r["article_no"]), r["lang"]), []).append(r)
    for (ref, no, lang), vs in by_art.items():
        where = f"{label(ref, no)} ({lang})"
        for k, v in enumerate(vs):
            vf, vt = v["valid_from"] or FAR_PAST, v["valid_to"] or OPEN_END
            if vf >= vt:
                out.append(AuditFinding("intervalle vide", "erreur", where, f"version {v['id']} : valable du {vf} au {vt}"))
            if v["status"] == "en_vigueur" and v["valid_to"]:
                out.append(AuditFinding("statut incohérent", "erreur", where, f"version {v['id']} « en_vigueur » mais valable jusqu'au {vt}"))
            if v["status"] in ("remplacee", "abrogee") and not v["valid_to"]:
                out.append(AuditFinding("statut incohérent", "erreur", where, f"version {v['id']} « {v['status']} » sans date de fin"))
            if k:
                prev = vs[k - 1]
                pt = prev["valid_to"] or OPEN_END
                if pt > vf:
                    out.append(AuditFinding("chevauchement", "erreur", where, f"versions {prev['id']} et {v['id']} se chevauchent ({vf} < {pt})"))
                elif pt < vf:
                    out.append(AuditFinding("trou entre versions", "alerte", where, f"aucune version en vigueur du {pt} au {vf}"))
    # un article présent dans une seule édition
    langs: dict[tuple, set] = {}
    for (ref, no, lang) in by_art:
        langs.setdefault((ref, no), set()).add(lang)
    for (ref, no), ls in langs.items():
        if ls != {"fr", "ar"}:
            out.append(AuditFinding("édition manquante", "info", label(ref, no), f"présent seulement en {', '.join(sorted(ls))}"))
    # divergences de nombres FR / AR sur les versions en vigueur
    for (ref, no), ls in langs.items():
        if ls == {"fr", "ar"}:
            f = by_art[(ref, no, "fr")][-1]
            a = by_art[(ref, no, "ar")][-1]
            s1, s2 = numerals_signature(f["content"]), numerals_signature(a["content"])
            if incompatibles(s1, s2):
                out.append(AuditFinding("divergence FR/AR", "alerte", label(ref, no), f"nombres FR [{s1}] ≠ AR [{s2}] : à relire sur les deux PDF"))
    # relations
    known = {(r["text_ref"], canon_no(r["article_no"])) for r in rows}
    for src, rel, tref, tart in conn.execute("SELECT src_text_id, relation, target_text_ref, target_article FROM relations"):
        if rel in ("modifie", "complete", "abroge") and tart and (tref, canon_no(tart)) not in known:
            out.append(AuditFinding("relation orpheline", "erreur", f"{rel} {label(tref, tart)}", f"texte source n° {src} vise un article absent de la base"))
        if rel == "abroge" and tart:
            has = any(v["status"] == "abrogee" for l in ("fr", "ar") for v in by_art.get((tref, canon_no(tart), l), []))
            if not has:
                out.append(AuditFinding("abrogation sans version abrogée", "erreur", label(tref, tart), "relation « abroge » mais aucune version au statut « abrogee »"))
    # deux textes qui réécrivent le même article à la même date
    same: dict[tuple, list] = {}
    for src, rel, tref, tart in conn.execute("SELECT src_text_id, relation, target_text_ref, target_article FROM relations WHERE relation='modifie'"):
        for v in by_art.get((tref, canon_no(tart), "fr"), []):
            same.setdefault((tref, canon_no(tart), v["valid_from"]), []).append(src)
    for (tref, tart, d), srcs in same.items():
        if len(set(srcs)) > 1:
            out.append(AuditFinding("modifications simultanées", "alerte", label(tref, tart), f"{len(set(srcs))} textes réécrivent cet article le {d}"))
    # opérations signalées « à vérifier » dans data/amendements.yaml
    if amendements_path and Path(amendements_path).exists():
        import yaml
        conf = yaml.safe_load(Path(amendements_path).read_text(encoding="utf-8")) or {}
        for op in conf.get("operations_manuelles", []) or []:
            if not op.get("verifie", False):
                out.append(AuditFinding("opération non vérifiée", "alerte", f"{op.get('texte')} art. {op.get('article_source')} → {op.get('cible')}",
                                        "saisie manuelle après OCR abîmé : à contrôler sur le PDF"))
        for line in conf.get("a_verifier", []) or []:
            out.append(AuditFinding("point à vérifier", "alerte", "data/amendements.yaml", str(line)))
    return out


def audit_markdown(findings: list[AuditFinding], stats: dict | None = None) -> str:
    n = {s: sum(1 for f in findings if f.severity == s) for s in ("erreur", "alerte", "info")}
    lines = ["# Audit de cohérence de la base (versions et conflits)", "",
             f"Résultat : **{n['erreur']} erreur(s)**, {n['alerte']} alerte(s), {n['info']} information(s)."]
    if stats:
        lines += ["", "| Mesure | Valeur |", "|---|---|"] + [f"| {k} | {v} |" for k, v in stats.items()]
    for sev, title in (("erreur", "Erreurs (à corriger)"), ("alerte", "Alertes (à expliquer ou à relire sur le PDF)"), ("info", "Informations")):
        fs = [f for f in findings if f.severity == sev]
        if fs:
            lines += ["", f"## {title}", "", "| Contrôle | Où | Détail |", "|---|---|---|"]
            lines += [f"| {f.check} | {f.where} | {f.detail} |" for f in fs]
    if not findings:
        lines += ["", "Aucune anomalie détectée."]
    return "\n".join(lines) + "\n"
