"""Enchaînement complet (semaine 4) : question -> recherche -> règles -> modèle -> vérification -> réponse citée avec trace.

Trois configurations, qui servent de lignes au tableau comparatif du rapport :
  v1      RAG simple : recherche + consigne v1 (vague). Pas de garde-fou, pas de contrôle.
  v2      + consigne v2 (règles explicites) + garde-fous G1..G4 (refus sans appeler le modèle) + contrôles V1, V3.
  regles  + règles juridiques R1..R16 : version en vigueur à la date de la question, articles abrogés remplacés,
          articles voisins joints, divergence FR/AR, priorités entre textes + contrôle V2 et trace des règles.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

from jurideazor.reasoning.conflicts import Conflict, find_conflicts, links_from_facts
from jurideazor.reasoning.gate import Decision, decide
from jurideazor.reasoning.legal import Candidate, Dossier, LegalKB
from jurideazor.reasoning.prompts import DISCLAIMER, build_messages
from jurideazor.reasoning.refs import REFUS, ContextItem, canon_no, digits_ascii, is_refusal, label
from jurideazor.reasoning.retrieve import Hit, Retriever
from jurideazor.reasoning.tools import ToolBox, ToolResult, run_native, tool_notes
from jurideazor.reasoning.verify import Verification, verify

MODES = ("v1", "v2", "regles")
TOOLS_MODES = ("off", "plan", "native")     # semaine 5 : off = pas d'outil ; plan = détection d'intention (déterministe) ; native = le modèle choisit
MONTHS = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7, "août": 8, "aout": 8,
          "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}


def detect_lang(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    ar = sum(1 for c in letters if "\u0600" <= c <= "\u06ff")
    return "ar" if letters and ar / len(letters) > 0.3 else "fr"


def detect_date(question: str, today: dt.date | None = None) -> tuple[str | None, str]:
    """Date à laquelle la question se place : ISO complète, « 15 mars 1995 », « mars 1995 », « en 1993 ».
    Retourne (date ISO ou None, note d'explication). None = pas de date dans la question (on prendra aujourd'hui)."""
    today = today or dt.date.today()
    q = digits_ascii(question.lower())
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", q)
    if m:
        return m.group(0), "date indiquée dans la question"
    m = re.search(r"\b(\d{1,2})(?:er)?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b", q)
    if m:
        return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}", "date indiquée dans la question"
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", q)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}", "date indiquée dans la question"
    m = re.search(r"\b(" + "|".join(MONTHS) + r")\s+(\d{4})\b", q)
    if m:
        return f"{m.group(2)}-{MONTHS[m.group(1)]:02d}-01", f"mois seul : on prend le 1er {m.group(1)} {m.group(2)}"
    m = re.search(r"(?:\ben\b|\bau\b|\bannée\b|\ben l'an\b|سنة|عام)\s*(?:l'an\s*)?(19[6-9]\d|20[0-4]\d)\b", q)
    if m and int(m.group(1)) != today.year:
        return f"{m.group(1)}-01-01", f"année seule : on prend le 1er janvier {m.group(1)}"
    return None, ""


@dataclass
class Answer:
    question: str
    mode: str
    lang: str
    date_ref: str
    date_note: str = ""
    text: str = ""
    refused: bool = False
    refusal_rule: str = ""            # G1..G4 / R0 (garde-fou) ou « modèle » (refus par le modèle)
    refusal_reason: str = ""
    items: list[ContextItem] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)
    proofs: dict[str, list[str]] = field(default_factory=dict)
    excluded: list[tuple] = field(default_factory=list)
    verification: Verification | None = None
    hits: list[Hit] = field(default_factory=list)
    decision: Decision | None = None
    conflicts: list[Conflict] = field(default_factory=list)      # semaine 5 : conflits de valeurs et divergences FR/AR (conflicts.py)
    tools: list[ToolResult] = field(default_factory=list)        # semaine 5 : outils appelés (tools.py)
    llm_calls: int = 0               # appels à generate() (cache compris)
    api_calls: int = 0               # appels réels au service (hors cache)


class RagPipeline:
    def __init__(self, retriever: Retriever, llm: Any, legal: LegalKB | None = None, mode: str = "regles", k: int = 5,
                 seuil_dense: float | None = 0.78, seuil_couverture: float = 0.40, max_chars: int = 900, max_tokens: int = 3500,
                 judge: bool = False, today: dt.date | None = None, tools: str = "off", toolbox: ToolBox | None = None):
        if mode not in MODES:
            raise ValueError(f"mode inconnu : {mode} (attendu : {', '.join(MODES)})")
        if mode == "regles" and legal is None:
            raise ValueError("le mode « regles » demande un LegalKB")
        self.r, self.llm, self.legal, self.mode, self.k = retriever, llm, legal, mode, k
        self.seuil_dense, self.seuil_couverture = seuil_dense, seuil_couverture
        self.max_chars, self.max_tokens, self.judge = max_chars, max_tokens, judge
        self.today = today
        if tools not in TOOLS_MODES:
            raise ValueError(f"mode d'outils inconnu : {tools} (attendu : {', '.join(TOOLS_MODES)})")
        self.tools_mode = tools
        self.toolbox = toolbox if toolbox is not None else (ToolBox(legal, retriever, today) if (tools != "off" and legal is not None) else None)
        if tools != "off" and self.toolbox is None:
            raise ValueError("les outils demandent le mode « regles » (base de connaissances juridiques)")

    # ------------------------------------------------------------------ appel du modèle (compte les appels)
    def _generate(self, a: Answer, system: str, user: str) -> str:
        before = getattr(self.llm, "stats", {}).get("api_calls", 0)
        out = self.llm.generate(user, system=system)
        a.llm_calls += 1
        a.api_calls += getattr(self.llm, "stats", {}).get("api_calls", 0) - before
        return out.strip()

    # ------------------------------------------------------------------ semaine 5 : conflits entre articles, puis outils
    def _conflicts_and_tools(self, a: Answer, question: str, date_ref: str) -> None:
        a.conflicts = find_conflicts(a.items, self.legal.texts, links_from_facts(self.legal.static_facts), date_ref)
        for i, c in enumerate(a.conflicts, 1):
            a.notes.append(c.note())
            a.trace.append(f"C{i} conflit {c.kind} : {c.detail} -> " + (f"{label(*c.winner)} l'emporte ({c.principle})" if c.resolved and c.winner else c.principle))
        if self.toolbox is None or self.tools_mode == "off":
            return
        if self.tools_mode == "native":
            before = getattr(self.llm, "stats", {}).get("api_calls", 0)
            a.tools = run_native(self.llm, self.toolbox, question, date_ref)
            a.llm_calls += 1
            a.api_calls += getattr(self.llm, "stats", {}).get("api_calls", 0) - before
        else:
            a.tools = self.toolbox.run_plan(question, date_ref)
        a.notes += tool_notes(a.tools)
        have = {it.key for it in a.items}
        for r in a.tools:
            for s in r.sources:                                   # la source d'un outil est jointe au contexte : citable et vérifiable
                key = (s["ref"], canon_no(s["no"]))
                if key not in have:
                    a.items.append(ContextItem(s["ref"], s["no"], s["lang"], s["content"], date=s["date"], url=s["url"], etat="en_vigueur", origin="outil"))
                    have.add(key)
        for r in a.tools:
            a.trace.append(f"OUTIL {r.name}({', '.join(f'{k}={v}' for k, v in r.args.items())}) -> " + (r.text if r.ok else f"refus : {r.error}"))

    def _lang_content(self, h: Hit, lang: str) -> tuple[str, str]:
        l = lang if lang in h.alts else h.lang
        return l, h.alts.get(l, h.content)

    def _refuse(self, a: Answer, rule: str, reason: str) -> Answer:
        a.refused, a.refusal_rule, a.refusal_reason = True, rule, reason
        a.text = REFUS.get(a.lang, REFUS["fr"])
        return a

    # ------------------------------------------------------------------ question -> réponse
    def answer(self, question: str, date_ref: str | None = None) -> Answer:
        lang = detect_lang(question)
        today = (self.today or dt.date.today()).isoformat()
        note = ""
        if date_ref:
            note = "date imposée"
        else:
            date_ref, note = detect_date(question, self.today)
            if not date_ref:
                date_ref, note = today, "aujourd'hui"
        a = Answer(question, self.mode, lang, date_ref, note)

        # G1 : périmètre, avant toute recherche (modes v2 et regles)
        if self.mode != "v1":
            d1 = decide(question, [], check_scope=True)
            if d1.rule.startswith("G1"):
                a.decision = d1
                a.trace.append(f"{d1.rule} : {d1.reason}")
                return self._refuse(a, d1.rule, d1.reason)

        hits = self.r.search(question, k=self.k)
        a.hits = hits

        if self.mode != "v1":
            dec = decide(question, hits, self.seuil_dense, self.seuil_couverture, check_scope=False)
            a.decision = dec
            if not dec.answer:
                a.trace.append(f"{dec.rule} : {dec.reason}")
                return self._refuse(a, dec.rule, dec.reason)
            a.trace.append(f"G1-G4 passés (score dense max {dec.metrics.get('dense_max')}, couverture {dec.metrics.get('couverture')})")

        if self.mode == "regles":
            cands = []
            for h in hits:
                l, content = self._lang_content(h, lang)
                cands.append(Candidate(h.ref, h.no, l, content, h.url, h.date, h.score))
            dossier: Dossier = self.legal.analyse(
                cands, date_ref, lang,
                content_lookup=self.r.get_passage,
                search_in_text=lambda ref: [Candidate(h.ref, h.no, *self._lang_content(h, lang), h.url, h.date, h.score)
                                            for h in self.r.search(question, k=1, restrict_ref=ref)])
            a.items, a.notes, a.excluded, a.proofs = dossier.items, dossier.all_notes(), dossier.excluded, dossier.proofs
            a.trace += dossier.trace
            if not a.items:
                why = "; ".join(f"{label(r, n)} : {w}" for r, n, w in a.excluded) or "aucun article retenu"
                a.trace.append(f"R0 aucun passage valable au {date_ref} : {why}")
                return self._refuse(a, "R0 aucun passage valable", why)
            self._conflicts_and_tools(a, question, date_ref)
            header, notes = "complet", a.notes
        else:
            for h in hits:
                l, content = self._lang_content(h, lang)
                a.items.append(ContextItem(h.ref, h.no, l, content, date=h.date, url=h.url, origin="recherche", score=h.score))
            header, notes = "simple", []

        system, user, used = build_messages(question, a.items, notes, date_ref=date_ref, version="v1" if self.mode == "v1" else "v2",
                                            header=header, max_chars=self.max_chars, max_tokens=self.max_tokens)
        a.items = used
        a.text = self._generate(a, system, user)
        if is_refusal(a.text):
            a.refused, a.refusal_rule, a.refusal_reason = True, "modèle", "le modèle a refusé (règle 7 de la consigne)"
            return a
        if self.mode != "v1":
            abrog = [(r, n) for r, n, why in a.excluded if why.startswith("abrogé")]
            a.verification = verify(a.text, a.items, question, abrogated=abrog, extra=[date_ref] + a.notes,
                                    llm=self.llm if self.judge else None)
            if self.judge:
                a.llm_calls += 1
        return a


def format_answer(a: Answer, trace: bool = False) -> str:
    out = [f"Question : {a.question}", f"Date de référence : {a.date_ref} ({a.date_note}) | mode : {a.mode} | langue : {a.lang}", ""]
    if a.refused:
        out.append(f"RÉPONSE : {a.text}")
        out.append(f"(refus : {a.refusal_rule} — {a.refusal_reason})")
    else:
        out += ["RÉPONSE :", a.text]
    if a.items and not (a.refused and a.refusal_rule != "modèle"):
        out += ["", "SOURCES :"]
        for it in a.items:
            etat = {"en_vigueur": "en vigueur", "abrogee": "abrogé", "non_suivi": ""}.get(it.etat, "")
            out.append(f"  - {label(it.ref, it.no)}" + (f" ({etat}, {it.date})" if etat else "") + (f" {it.url}" if it.url else "") +
                       (f"  [{it.origin}]" if it.origin != "recherche" else ""))
    if a.conflicts:
        out += ["", "CONFLITS :"] + [f"  - {c.note()}" for c in a.conflicts]
    if a.tools:
        out += ["", "OUTILS (calculs faits par le programme) :"] + [f"  - {r.name} : {r.text if r.ok else 'refus : ' + r.error}" for r in a.tools]
    if a.notes:
        out += ["", "NOTES DES RÈGLES :"] + [f"  - {n}" for n in a.notes]
    if trace and a.trace:
        out += ["", "RAISONNEMENT (règles appliquées) :"] + [f"  {t}" for t in a.trace]
        for k, v in a.proofs.items():
            out += ["", f"  Preuve de « {k.split(' : ')[0]} » :"] + [f"    {l}" for l in v]
    if a.verification is not None and not a.refused:
        v = a.verification
        out += ["", "VÉRIFICATIONS :"]
        if not v.alerts:
            out.append(f"  ✓ {v.n_citations} citation(s) trouvée(s) dans les passages, {v.n_numbers} nombre(s) vérifié(s)")
        for al in v.alerts:
            out.append(f"  ⚠ {al.kind} : {al.detail}")
    out += ["", DISCLAIMER, f"(appels au modèle : {a.llm_calls}, dont {a.api_calls} hors cache)"]
    return "\n".join(out)


def build_pipeline(cfg: dict, mode: str = "regles", use_dense: bool = True, judge: bool = False, llm=None, tools: str = "off") -> RagPipeline:
    from jurideazor.llm.client import LLMClient
    rag = cfg.get("rag", {}) or {}
    retriever = Retriever.from_cfg(cfg, model_name=rag.get("model", "intfloat/multilingual-e5-small"), use_dense=use_dense)
    if retriever.dense_error:
        print(f"[recherche] {retriever.dense_error}")
    legal = LegalKB.from_cfg(cfg) if mode == "regles" else None
    if legal is not None and not legal.ready:
        print("[règles] table relations vide : lancez d'abord `python scripts/build_versions.py` (semaine 3) ou `git pull` — "
              "sans cela les règles de version/abrogation ne s'appliquent pas.")
    return RagPipeline(retriever, llm or LLMClient(cfg), legal, mode, k=rag.get("k", 5), seuil_dense=rag.get("seuil_dense", 0.78),
                       seuil_couverture=rag.get("seuil_couverture", 0.40), max_chars=rag.get("max_chars", 900),
                       max_tokens=rag.get("max_tokens", 3500), judge=judge, tools=tools if mode == "regles" else "off")
