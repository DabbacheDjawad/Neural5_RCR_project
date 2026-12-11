"""Semaine 5 — Explicabilité : parcours, règles avec preuve, confiance motivée, trajectoire.

explain(answer)          -> Explanation  (steps, rules, confidence, trajectory)
compute_confidence(a)    -> Confidence
trajectory(a)            -> list[str]
parse_trace_line(s)      -> dict
render_text(e)           -> str
render_markdown(e)       -> str
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from jurideazor.reasoning.rag import Answer

# ------------------------------------------------------------------ data classes

@dataclass
class Confidence:
    level: str          # élevée | moyenne | faible | refus
    reasons: list[str] = field(default_factory=list)


@dataclass
class Step:
    id: str
    phase: str
    title: str
    status: str         # ok | info | warn | stop
    detail: str = ""
    items: list[dict] = field(default_factory=list)


@dataclass
class Explanation:
    steps: list[Step]
    rules: list[dict]
    confidence: Confidence
    trajectory: list[str]


# ------------------------------------------------------------------ parse_trace_line

_TRACE_RE = re.compile(r"^(R\d+(?:\s+\w+)?)\s+(.*?)(?:\s*:\s*(.*))?$")


def parse_trace_line(line: str) -> dict:
    """'R5 abrogation ultérieure : loi 90-11 art. 22 sera abrogé' -> {rule, name, text}."""
    m = re.match(r"^(R\d+)\s+([^:]+?)(?:\s*:\s*(.*))?$", line.strip())
    if m:
        return {"rule": m.group(1), "name": m.group(2).strip(), "text": (m.group(3) or "").strip()}
    return {"rule": "", "name": "", "text": line.strip()}


# ------------------------------------------------------------------ trajectory

def trajectory(a: "Answer") -> list[str]:
    """Séquence de nœuds du parcours : question -> recherche -> ... -> verification."""
    traj = ["question"]
    if a.decision is not None and a.refused and a.refusal_rule and not a.refusal_rule.startswith("modèle"):
        traj.append(f"refus:{a.refusal_rule.split()[0].lower()}")
        return traj
    traj.append("recherche")
    if a.mode != "v1":
        traj.append("garde_fous")
    if a.refused and a.refusal_rule and not a.refusal_rule.startswith("modèle"):
        traj.append(f"refus:{a.refusal_rule.split()[0].lower()}")
        return traj
    if a.mode == "regles":
        traj.append("regles")
        # règles dérivées de la trace
        for t in a.trace:
            m = re.match(r"^(R\d+)", t)
            if m:
                rule_id = m.group(1)
                node = f"regles:{rule_id}"
                if node not in traj:
                    traj.append(node)
        if a.conflicts:
            traj.append("conflits")
            for c in a.conflicts:
                if c.kind == "fr_ar":
                    traj.append("conflit:fr_ar")
                else:
                    status = "resolu" if c.resolved else "non_resolu"
                    traj.append(f"conflit:{c.kind}:{status}")
        if a.tools:
            for t in a.tools:
                traj.append(f"outil:{t.name}")
    traj.append("modele")
    if a.refused and a.refusal_rule == "modèle":
        traj.append("refus:modele")
        return traj
    traj.append("verification")
    return traj


# ------------------------------------------------------------------ compute_confidence

def compute_confidence(a: "Answer") -> Confidence:
    if a.refused:
        return Confidence("refus", [a.refusal_reason or "question hors périmètre ou corpus insuffisant"])

    reasons: list[str] = []
    penalties = 0

    # vérification
    if a.verification is not None:
        alerts = a.verification.alerts if hasattr(a.verification, "alerts") else []
        bad_kinds = [al.kind for al in alerts if al.kind in ("citation_fausse", "nombre_absent")]
        if bad_kinds:
            penalties += len(bad_kinds)
            reasons.append(f"vérification : {len(bad_kinds)} alerte(s) ({', '.join(bad_kinds)})")

    # conflits
    for c in a.conflicts:
        if c.penalty:
            penalties += 1
            if c.kind == "fr_ar":
                reasons.append("divergence entre les éditions FR et AR : afficher les deux")
            else:
                reasons.append(f"conflit non résolu ({c.detail[:80]})")

    # sources
    if not a.items:
        penalties += 2
        reasons.append("aucune source dans le corpus")
    elif len(a.items) == 1:
        reasons.append("une seule source trouvée")

    # règles appliquées
    rule_ids = {re.match(r"R\d+", t).group() for t in a.trace if re.match(r"R\d+", t)}
    if rule_ids:
        reasons.append(f"règles appliquées : {', '.join(sorted(rule_ids))}")

    if penalties == 0:
        level = "élevée"
        if not reasons:
            reasons.append("sources trouvées, règles appliquées, vérification sans alerte")
    elif penalties == 1:
        level = "moyenne"
    else:
        level = "faible"

    return Confidence(level, reasons)


# ------------------------------------------------------------------ explain

def explain(a: "Answer") -> Explanation:
    steps: list[Step] = []
    traj = trajectory(a)

    # 1. Question
    date_detail = f"date : {a.date_ref} ({a.date_note})" if a.date_note else f"date : {a.date_ref}"
    steps.append(Step("question", "Entrée", f"Question en {a.lang}", "info", date_detail))

    # 2. Recherche
    n_hits = len(a.hits) if a.hits else len(a.items)
    steps.append(Step("recherche", "Recherche", f"{n_hits} passage(s) retrouvé(s)", "ok" if n_hits else "warn",
                       items=[{"ref": h.ref, "no": h.no, "score": round(getattr(h, "score", 0), 3)} for h in (a.hits or [])]))

    # 3. Garde-fous (modes v2 et regles)
    if a.mode != "v1":
        if a.refused and a.refusal_rule and a.refusal_rule[0] == "G":
            steps.append(Step("garde_fous", "Garde-fous", f"Refus : {a.refusal_rule}", "stop", a.refusal_reason))
            steps.append(Step("modele", "Modèle", "Non appelé (refus avant)", "stop"))
            return Explanation(steps, [], Confidence("refus", [a.refusal_reason]), traj)
        dec = a.decision
        detail = ""
        if dec:
            m = dec.metrics if hasattr(dec, "metrics") else {}
            detail = f"score dense max {m.get('dense_max', '?')}, couverture {m.get('couverture', '?')}"
        steps.append(Step("garde_fous", "Garde-fous", "G1-G4 passés", "ok", detail))

    # 4. Règles juridiques
    if a.mode == "regles":
        rule_lines = [t for t in a.trace if re.match(r"R\d+", t)]
        steps.append(Step("regles", "Règles juridiques", f"{len(rule_lines)} règle(s) appliquée(s)", "ok" if rule_lines else "info",
                           items=[{"règle": t[:120]} for t in rule_lines]))

        # 5. Conflits
        if a.conflicts:
            unresolved = [c for c in a.conflicts if not c.resolved]
            status = "warn" if unresolved else "ok"
            steps.append(Step("conflits", "Conflits", f"{len(a.conflicts)} conflit(s), {len(unresolved)} non résolu(s)", status,
                               items=[{"type": c.kind, "detail": c.detail[:80], "résolu": c.resolved} for c in a.conflicts]))

        # 6. Outils
        if a.tools:
            steps.append(Step("outils", "Outils de calcul", f"{len(a.tools)} outil(s) appelé(s)", "ok",
                               items=[{"outil": t.name, "ok": t.ok, "résultat": t.text[:80] if t.ok else t.error} for t in a.tools]))

    # 7. Modèle
    if a.refused and a.refusal_rule == "modèle":
        steps.append(Step("modele", "Modèle", "Refus par le modèle", "stop", a.refusal_reason))
        return Explanation(steps, [], Confidence("refus", [a.refusal_reason]), traj)
    steps.append(Step("modele", "Modèle", f"{a.llm_calls} appel(s) ({a.api_calls} hors cache)", "ok"))

    # 8. Vérification
    if a.verification is not None:
        alerts = a.verification.alerts if hasattr(a.verification, "alerts") else []
        vstatus = "warn" if alerts else "ok"
        steps.append(Step("verification", "Vérification", f"{len(alerts)} alerte(s)", vstatus,
                           items=[{"type": al.kind, "détail": al.detail[:80]} for al in alerts]))
    else:
        steps.append(Step("verification", "Vérification", "non effectuée (mode v1)", "info"))

    # Rules with proofs
    rules_out = []
    for t in a.trace:
        parsed = parse_trace_line(t)
        if not parsed["rule"]:
            continue
        proof = a.proofs.get(t, a.proofs.get(parsed["rule"], []))
        if not proof:
            # try partial key match
            for k, v in a.proofs.items():
                if parsed["rule"] in k:
                    proof = v
                    break
        rules_out.append({**parsed, "preuve": proof})

    conf = compute_confidence(a)
    return Explanation(steps, rules_out, conf, traj)


# ------------------------------------------------------------------ render

def render_text(e: Explanation, with_proofs: bool = False) -> str:
    lines = ["=== PARCOURS ==="]
    for s in e.steps:
        icon = {"ok": "✓", "info": "ℹ", "warn": "⚠", "stop": "■"}.get(s.status, "·")
        lines.append(f"  {icon} [{s.phase}] {s.title}" + (f" — {s.detail}" if s.detail else ""))
    lines += ["", "=== CONFIANCE ===", f"  {e.confidence.level}"]
    for r in e.confidence.reasons:
        lines.append(f"  · {r}")
    if e.rules:
        lines += ["", "=== RÈGLES ==="]
        for r in e.rules:
            lines.append(f"  {r['rule']} {r['name']} : {r['text']}")
            if with_proofs and r.get("preuve"):
                lines.append(f"  Preuve {r['rule']} :")
                for p in r["preuve"]:
                    lines.append(f"    {p}")
    lines += ["", "=== TRAJECTOIRE ===", "  " + " → ".join(e.trajectory)]
    return "\n".join(lines)


def render_markdown(e: Explanation) -> str:
    lines = ["## Parcours\n", "| Étape | Phase | Statut | Détail |", "|---|---|---|---|"]
    for s in e.steps:
        lines.append(f"| {s.title} | {s.phase} | {s.status} | {s.detail} |")
    lines += ["", f"**Confiance : {e.confidence.level}**"]
    for r in e.confidence.reasons:
        lines.append(f"- {r}")
    if e.rules:
        lines += ["", "## Règles appliquées\n", "| Règle | Nom | Texte |", "|---|---|---|"]
        for r in e.rules:
            lines.append(f"| {r['rule']} | {r['name']} | {r['text']} |")
    lines += ["", "**Trajectoire :** " + " → ".join(e.trajectory)]
    return "\n".join(lines)
