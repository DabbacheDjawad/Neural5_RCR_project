"""Dossier juridique d'une question (semaine 4) : on applique les règles aux articles retrouvés par la recherche.

Entrée  : les articles candidats (texte, numéro) retrouvés par la recherche + la date de la question.
Sortie  : un Dossier = les passages à donner au modèle (version en vigueur à cette date, remplaçants des articles
          abrogés, articles voisins), les articles écartés, des notes (abrogation, évolution, divergence FR/AR,
          priorité) et la trace des règles appliquées.
La recherche trouve des articles « ressemblants » ; les règles décident lesquels sont encore valables à la date.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Callable

from jurideazor.ontology import concepts_of, sort_key_article
from jurideazor.reasoning.engine import KB
from jurideazor.reasoning.facts import load_facts, relations_ready
from jurideazor.reasoning.prompts import clip
from jurideazor.reasoning.refs import ContextItem, canon_no, label, prettify
from jurideazor.reasoning.rules import build_engine


EDITION_REFERENCE = "ar"      # édition de référence pour l'AFFICHAGE (l'arabe est l'édition originale du JO) ; ce n'est PAS une règle de décision : docs/edition_reference.md


@dataclass
class Candidate:
    ref: str
    no: str | None
    lang: str = "fr"
    content: str = ""
    url: str = ""
    date: str = ""
    score: float | None = None


@dataclass
class Dossier:
    date_ref: str
    items: list[ContextItem]
    excluded: list[tuple[str, str | None, str]]
    notes: list[str]
    trace: list[str]
    proofs: dict[str, list[str]]
    kb: KB | None = None

    def all_notes(self) -> list[str]:
        """Notes de dossier (abrogation, priorités) + notes de chaque passage (évolution, divergence, complément), étiquetées."""
        out = list(self.notes)
        for it in self.items:
            out += [f"{label(it.ref, it.no)} : {n}." for n in it.notes]
        return out


class LegalKB:
    def __init__(self, conn: sqlite3.Connection, amendements_path=None):
        self.conn = conn
        self.engine = build_engine()
        self.ready = relations_ready(conn)
        self.static_facts = load_facts(conn, amendements_path)
        self.articles = {(f[1], f[2]) for f in self.static_facts if f[0] == "article"}
        self.versions = {f[1]: f for f in self.static_facts if f[0] == "version"}
        self.texts = {f[1]: f for f in self.static_facts if f[0] == "texte"}

    @classmethod
    def from_cfg(cls, cfg: dict) -> "LegalKB":
        conn = sqlite3.connect(cfg["paths"]["db"])
        return cls(conn, cfg["paths"]["data_dir"] / "amendements.yaml")

    # ------------------------------------------------------------------ contenu des versions
    def _content(self, vid: int) -> str:
        row = self.conn.execute("SELECT content FROM article_versions WHERE id = ?", (vid,)).fetchone()
        return row[0] if row else ""

    def _url(self, vid: int) -> str:
        row = self.conn.execute("""SELECT t.source_url FROM article_versions v JOIN texts t ON t.id = v.source_text_id
                                   WHERE v.id = ?""", (vid,)).fetchone()
        return row[0] if row and row[0] else ""

    def _item_from_versions(self, kb: KB, ref: str, no: str, lang: str, origin: str, fallback_url: str = "",
                            log: Callable[[tuple], str] | None = None) -> ContextItem | None:
        by_lang = {b["?L"]: b["?V"] for b in kb.query(("applicable", "?V", ref, no, "?L"))}
        for l in dict.fromkeys([lang, "fr", "ar"]):
            if l in by_lang:
                vid = by_lang[l]
                break
        else:
            return None
        vf = self.versions[vid]
        notes: list[str] = []
        flags: list[str] = []
        evol = sorted(kb.query(("evolution_ulterieure", ref, no, "?D", "?T", "?K")), key=lambda b: b["?D"])
        for b in evol:
            verbe = "abrogée" if b["?K"] == "abrogation" else "remplacée"
            notes.append(f"cette version sera {verbe} le {b['?D']} par {label(b['?T'])}")
            if log:
                log(("evolution_ulterieure", ref, no, b["?D"], b["?T"], b["?K"]))
        for b in kb.query(("divergence_fr_ar", ref, no, "?S1", "?S2")):
            other = "fr" if lang == "ar" else "ar"
            other_txt = clip(self._content(by_lang[other]), 320) if other in by_lang else ""
            notes.append(f"divergence entre les éditions FR (nombres {b['?S1']}) et AR (nombres {b['?S2']}) : donner les DEUX valeurs en les attribuant à chaque édition "
                         "(arabe = édition originale, française = traduction), signaler l'écart, indiquer que la confiance est réduite et qu'aucun texte réglant ce désaccord "
                         "n'a été trouvé dans le corpus (absence de preuve, pas un fait établi), renvoyer au Journal officiel ; ne pas choisir une édition en silence"
                         + (f". Texte de l'autre édition ({other.upper()}) : « {other_txt} »" if other_txt else ""))
            flags.append("divergence_fr_ar")
            if log:
                log(("divergence_fr_ar", ref, no, b["?S1"], b["?S2"]))
                log(("confiance_reduite", ref, no, "divergence FR/AR"))
        if kb.holds(("valeur_indicative", ref)):
            notes.append("circulaire : interprétation de l'administration, ne s'impose pas au juge")
            if log:
                log(("valeur_indicative", ref))
        return ContextItem(ref=ref, no=no, lang=lang if lang in by_lang else ("fr" if "fr" in by_lang else "ar"),
                           content=self._content(vid), date=vf[5] if vf[5] != "0001-01-01" else "", etat="en_vigueur",
                           url=self._url(vid) or fallback_url, origin=origin, notes=notes, flags=flags)

    # ------------------------------------------------------------------ analyse d'une question
    def analyse(self, candidates: list[Candidate], date_ref: str, lang: str = "fr",
                content_lookup: Callable[[str, str, str], tuple[str, str] | None] | None = None,
                search_in_text: Callable[[str], list[Candidate]] | None = None,
                join_limit: int = 3, max_items: int = 6) -> Dossier:
        """content_lookup(ref, no, lang) -> (contenu, url) | None : texte d'un article hors base de versions (ex. ord. 97-03 art. 2).
        search_in_text(ref) -> candidats de la question restreints à ce texte (cas : abrogé sans reprise référencée)."""
        dyn: list[tuple] = [("date_ref", date_ref)]
        for c in candidates:
            if c.no:
                dyn.append(("candidat", c.ref, canon_no(c.no)))
                for th in concepts_of(c.content or ""):
                    dyn.append(("theme", c.ref, canon_no(c.no), th))
        kb = self.engine.run(self.static_facts + dyn)

        items: list[ContextItem] = []
        excluded: list[tuple[str, str | None, str]] = []
        notes: list[str] = []
        trace: list[str] = []
        proofs: dict[str, list[str]] = {}

        def log(fact: tuple) -> str:
            d = kb.deriv.get(fact)
            if not d:
                return ""
            line = f"{d.rule} : {prettify(d.text)}"
            if line not in proofs:
                trace.append(line)
                proofs[line] = kb.explain(fact)
            return prettify(d.text)

        seen: set[tuple[str, str | None]] = set()

        def add(item: ContextItem) -> None:
            if item.key not in seen:
                seen.add(item.key)
                items.append(item)

        def raw_item(c: Candidate, origin: str = "recherche") -> ContextItem:
            texte = self.texts.get(c.ref)
            return ContextItem(ref=c.ref, no=canon_no(c.no), lang=c.lang, content=c.content, date=c.date or (texte[4] if texte else ""),
                               etat="non_suivi", url=c.url, origin=origin, score=c.score)

        for c in candidates:
            no = canon_no(c.no)
            if kb.holds(("pas_encore_en_vigueur", c.ref)):
                excluded.append((c.ref, no, f"texte pas encore en vigueur au {date_ref} : {log(('pas_encore_en_vigueur', c.ref))}"))
                continue
            if not no or (c.ref, no) not in self.articles:
                it = raw_item(c)
                if kb.holds(("valeur_indicative", c.ref)):
                    it.notes.append("circulaire : interprétation de l'administration, ne s'impose pas au juge")
                    log(("valeur_indicative", c.ref))
                add(it)
                continue
            if kb.holds(("inexistant", c.ref, no, date_ref)):
                excluded.append((c.ref, no, f"article inexistant au {date_ref} : {log(('inexistant', c.ref, no, date_ref))}"))
                continue
            abrog = kb.query(("abrogue", c.ref, no, "?T", "?A"))
            if abrog:
                b = abrog[0]
                log(("abrogue", c.ref, no, b["?T"], b["?A"]))
                excluded.append((c.ref, no, f"abrogé depuis le {b['?A']} par {label(b['?T'])}"))
                notes.append(f"{label(c.ref, no)} est ABROGÉ depuis le {b['?A']} par {label(b['?T'])} : ne pas le présenter comme règle actuelle.")
                found = False
                for r in kb.query(("regle_actuelle", c.ref, no, "?R2", "?N2", "?K")):
                    log(("regle_actuelle", c.ref, no, r["?R2"], r["?N2"], r["?K"]))
                    rep = None
                    if (r["?R2"], r["?N2"]) in self.articles:
                        rep = self._item_from_versions(kb, r["?R2"], r["?N2"], lang, "regle_actuelle", log=log)
                    elif content_lookup:
                        got = content_lookup(r["?R2"], r["?N2"], lang)
                        if got:
                            texte = self.texts.get(r["?R2"])
                            rep = ContextItem(ref=r["?R2"], no=r["?N2"], lang=lang, content=got[0], url=got[1],
                                              date=texte[4] if texte else "", etat="non_suivi", origin="regle_actuelle")
                    if rep:
                        rep.notes.append(f"remplace {label(c.ref, no)} (abrogé)")
                        add(rep)
                        found = True
                if not found:
                    for t in kb.query(("consulter_texte", "?T", c.ref, no)):
                        log(("consulter_texte", t["?T"], c.ref, no))
                        for cand in (search_in_text(t["?T"]) if search_in_text else [])[:1]:
                            it = raw_item(cand, "texte_abrogeant")
                            it.notes.append(f"texte qui abroge {label(c.ref, no)}")
                            add(it)
                continue
            it = self._item_from_versions(kb, c.ref, no, lang, "recherche", c.url, log)
            if it is None:
                it = raw_item(c)
            it.score = c.score
            add(it)

        # règle de l'époque : la recherche a renvoyé le texte récent, mais la question date d'avant lui
        for _, r_old, n_old, r_new, n_new in sorted(kb.facts_of("regle_de_l_epoque")):
            it = self._item_from_versions(kb, r_old, n_old, lang, "regle_de_l_epoque", log=log)
            if it:
                log(("regle_de_l_epoque", r_old, n_old, r_new, n_new))
                it.notes.append(f"remplacé plus tard par {label(r_new, n_new)}")
                add(it)

        # articles voisins (12 bis pour 12, 73-1…73-6 pour 73)
        kept = {k for k in seen}
        voisins: dict[tuple[str, str], str] = {}
        for _, ref, n2, n in kb.facts_of("a_joindre"):
            if (ref, n) in kept and (ref, n2) not in kept:
                voisins.setdefault((ref, n2), n)
        for (ref, n2), n in sorted(voisins.items(), key=lambda kv: (kv[0][0], sort_key_article(kv[0][1])))[:join_limit]:
            it = self._item_from_versions(kb, ref, n2, lang, "complement", log=log)
            if it:
                log(("a_joindre", ref, n2, n))
                it.notes.append(f"complète l'article {n}")
                add(it)

        # priorités entre candidats conservés
        live = {it.key for it in items if it.etat != "abrogee"}
        n_prior = 0
        for _, r1, n1, r2, n2, motif in sorted(kb.facts_of("prevaut")):
            if (r1, n1) in live and (r2, n2) in live and n_prior < 3:
                txt = log(("prevaut", r1, n1, r2, n2, motif))
                notes.append(f"En cas de contradiction : {label(r1, n1)} l'emporte sur {label(r2, n2)} ({motif}).")
                n_prior += 1

        # les règles qui répondent directement (remplaçant d'un article abrogé, règle de l'époque) passent en premier,
        # les articles voisins en dernier : si la consigne doit être raccourcie, on coupe par la fin
        priorite = {"regle_actuelle": 0, "regle_de_l_epoque": 0, "recherche": 1, "texte_abrogeant": 1, "complement": 2}
        items = sorted(items, key=lambda it: priorite.get(it.origin, 1))[:max_items]
        return Dossier(date_ref, items, excluded, notes, trace, proofs, kb)

    # ------------------------------------------------------------------ API simple (même esprit que le test de la semaine 3)
    def version_at(self, ref: str, no: str, date_ref: str, lang: str = "fr") -> dict:
        no = canon_no(no)
        kb = self.engine.run(self.static_facts + [("date_ref", date_ref), ("candidat", ref, no)])
        out: dict = {"ref": ref, "no": no, "date": date_ref, "status": "inconnu", "version": None,
                     "remplacee_depuis": None, "abroge_par": None, "regle_actuelle": [], "divergence_fr_ar": False}
        if (ref, no) not in self.articles:
            return out
        if kb.holds(("inexistant", ref, no, date_ref)):
            out["status"] = "inexistant"
            return out
        ab = kb.query(("abrogue", ref, no, "?T", "?A"))
        if ab:
            out["status"] = "abrogee"
            out["abroge_par"] = {"texte": ab[0]["?T"], "depuis": ab[0]["?A"]}
            out["regle_actuelle"] = [(b["?R2"], b["?N2"]) for b in kb.query(("regle_actuelle", ref, no, "?R2", "?N2", "?K"))]
            return out
        for b in kb.query(("applicable", "?V", ref, no, lang)):
            vf = self.versions[b["?V"]]
            intro = kb.query(("introduit", b["?V"], "?T"))
            out["status"] = "en_vigueur"
            out["version"] = {"id": vf[1], "valid_from": vf[5], "valid_to": None if vf[6] == "9999-12-31" else vf[6],
                              "source": intro[0]["?T"] if intro else None, "content": self._content(vf[1])}
        later = sorted(kb.query(("evolution_ulterieure", ref, no, "?D", "?T", "?K")), key=lambda b: b["?D"])
        if later:
            out["remplacee_depuis"] = later[0]["?D"]
        out["divergence_fr_ar"] = bool(kb.query(("divergence_fr_ar", ref, no, "?S1", "?S2")))
        return out
