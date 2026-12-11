"""Réponse du pipeline -> dictionnaire JSON pour l'interface web, l'évaluation et `scripts/ask.py --json`.

Un seul endroit assemble : la réponse, les fiches sources (texte exact FR/AR, version, Journal officiel), le rapprochement
citation -> fiche, l'explication (parcours, règles, confiance motivée, trajectoire), les conflits et les outils.
"""
from __future__ import annotations

from jurideazor.reasoning.explain import explain
from jurideazor.reasoning.prompts import DISCLAIMER
from jurideazor.reasoning.sources import build_sources, citation_report, link_citations


def answer_payload(a, pipe, conn=None) -> dict:
    conn = conn if conn is not None else (pipe.legal.conn if pipe.legal is not None else None)
    cards = build_sources(a, conn) if conn is not None else []
    ex = explain(a)
    report = citation_report(a, cards)
    return {
        "question": a.question,
        "date_ref": a.date_ref,
        "date_note": a.date_note,
        "lang": a.lang,
        "mode": a.mode,
        "refused": a.refused,
        "refusal": {"rule": a.refusal_rule, "reason": a.refusal_reason} if a.refused else None,
        "answer": a.text,
        "answer_html": link_citations(a.text or "", cards),
        "confidence": ex.confidence.__dict__,
        "steps": [s.__dict__ for s in ex.steps],
        "rules": ex.rules,
        "trajectory": ex.trajectory,
        "sources": [c.as_dict() for c in cards],
        "citations": report,
        "unfounded_citations": [r["citation"] for r in report if r["statut"] != "fondée"],
        "conflicts": [c.as_dict() for c in a.conflicts],
        "tools": [t.as_dict() for t in a.tools],
        "excluded": [{"source": f"{r} art. {n}", "raison": w} for r, n, w in a.excluded],
        "disclaimer": DISCLAIMER,
        "stats": {"llm_calls": a.llm_calls, "api_calls": a.api_calls},
    }
