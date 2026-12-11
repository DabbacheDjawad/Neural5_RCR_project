"""Semaine 5 - Outils réels : le modèle DEMANDE, le programme EXÉCUTE (chapitre 6).

Un modèle de langage ne calcule pas de façon fiable. Ici, tout chiffre calculé vient d'un programme déterministe, et toute
valeur de la loi est LUE dans l'article en vigueur à la date de la question (jamais écrite de mémoire) :

  anciennete(date_debut, date_fin)        années / mois / jours entre deux dates (arithmétique de calendrier)
  duree_legale(date)                      durée légale hebdomadaire en vigueur à la date (art. 22 de la 90-11, puis l'article qui le remplace)
  heures_supplementaires_max(date)        plafond d'heures supplémentaires = pourcentage de l'art. 31 x durée légale du jour
  conge_annuel(mois_travailles, date)     congé annuel = taux par mois et plafond lus dans l'art. 41
  periode_essai(date)                     durées maximales des éditions FR et AR, avec leur divergence (art. 18) : aucune édition n'est choisie
  version_en_vigueur(ref, article, date)  statut et version d'un article à une date

Garde-fous (cours, « limites des agents ») :
  - liste fermée d'outils, tous de niveau 1 (« lire / calculer », aucun effet sur le monde) : pas de validation humaine nécessaire ;
  - arguments validés (types, dates ISO, bornes) ; au plus MAX_CALLS appels par question ;
  - si la valeur n'est pas comprise dans le texte, l'outil REFUSE (ok=False) au lieu de deviner ;
  - chaque résultat porte ses sources (article, version, lien) : elles sont jointes au contexte, donc citables et vérifiables.

Deux façons de déclencher un outil :
  plan()        détection d'intention par motifs : déterministe, sans appel au modèle, rejouable (mode par défaut, évaluation)
  run_native()  le modèle choisit l'outil par « function calling » (1 appel de plus) ; mode --tools native
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from jurideazor.reasoning.numbers import extract_quantities, values_by_unit
from jurideazor.reasoning.refs import canon_no, digits_ascii, label

MAX_CALLS = 3
LAW = "loi:90-11"


class ToolError(Exception):
    """Erreur attendue d'un outil (argument invalide, valeur introuvable dans le texte) : devient un résultat ok=False."""


@dataclass
class ToolResult:
    name: str
    args: dict
    ok: bool
    text: str = ""                       # phrase lisible (donnée au modèle comme NOTE et affichée dans l'interface)
    value: dict = field(default_factory=dict)
    sources: list[dict] = field(default_factory=list)      # [{ref, no, lang, date, url, content}]
    error: str = ""

    def as_dict(self) -> dict:
        return {"name": self.name, "args": self.args, "ok": self.ok, "text": self.text or self.error, "value": self.value,
                "sources": [{k: v for k, v in s.items() if k != "content"} for s in self.sources]}


def _date(s: Any, field_name: str = "date") -> dt.date:
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        raise ToolError(f"{field_name} invalide : « {s} » (format attendu AAAA-MM-JJ)") from None


def _add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def _fmt(x: float) -> str:
    return f"{x:g}".replace(".", ",")


class ToolBox:
    def __init__(self, kb, retriever=None, today: dt.date | None = None):
        self.kb, self.retriever, self.today = kb, retriever, today or dt.date.today()
        self.registry: dict[str, tuple[Callable[..., ToolResult], dict]] = {}
        self._register()

    # ------------------------------------------------------------------ lecture d'une règle à une date
    def _rule(self, ref: str, no: str, date: str, lang: str = "fr") -> dict:
        """Texte de l'article en vigueur à la date ; si l'article est abrogé, texte de celui qui le remplace (renvoi de data/amendements.yaml)."""
        info = self.kb.version_at(ref, no, date, lang)
        st = info["status"]
        if st == "en_vigueur" and info["version"]:
            v = info["version"]
            return {"ref": ref, "no": no, "lang": lang, "date": v["valid_from"], "url": self.kb._url(v["id"]), "content": v["content"],
                    "remplace": None, "remplacee_depuis": info["remplacee_depuis"]}
        if st == "abrogee":
            for r2, n2 in info["regle_actuelle"]:
                got = self.retriever.get_passage(r2, n2, lang) if self.retriever else None
                if got:
                    return {"ref": r2, "no": n2, "lang": lang, "date": (self.kb.texts.get(r2) or ("", "", "", "", ""))[4], "url": got[1],
                            "content": got[0], "remplace": f"{label(ref, no)} abrogé le {info['abroge_par']['depuis']}", "remplacee_depuis": None}
            raise ToolError(f"{label(ref, no)} est abrogé au {date} et l'article qui le remplace n'est pas disponible dans la base")
        if st == "inexistant":
            raise ToolError(f"{label(ref, no)} n'existe pas encore au {date}")
        raise ToolError(f"{label(ref, no)} : article inconnu de la base ({st})")

    @staticmethod
    def _src(r: dict) -> dict:
        return {"ref": r["ref"], "no": r["no"], "lang": r["lang"], "date": r["date"], "url": r["url"], "content": r["content"]}

    # ------------------------------------------------------------------ les outils
    def anciennete(self, date_debut: str, date_fin: str | None = None) -> ToolResult:
        d0, d1 = _date(date_debut, "date_debut"), _date(date_fin or self.today.isoformat(), "date_fin")
        if d1 < d0:
            raise ToolError("la date de fin précède la date de début")
        m = (d1.year - d0.year) * 12 + d1.month - d0.month - (1 if d1.day < d0.day else 0)
        days = (d1 - _add_months(d0, m)).days
        y, mo = divmod(m, 12)
        val = {"annees": y, "mois": mo, "jours": days, "total_mois": m, "total_jours": (d1 - d0).days}
        txt = f"Ancienneté du {d0.isoformat()} au {d1.isoformat()} : {y} an(s), {mo} mois et {days} jour(s) ({m} mois complets, {(d1 - d0).days} jours au total)."
        return ToolResult("anciennete", {"date_debut": d0.isoformat(), "date_fin": d1.isoformat()}, True, txt, val)

    def duree_legale(self, date: str | None = None) -> ToolResult:
        date = _date(date or self.today.isoformat()).isoformat()
        r = self._rule(LAW, "22", date)
        hrs = [q.value for q in extract_quantities(r["content"]) if q.unit == "heure"]
        if not hrs:
            raise ToolError(f"{label(r['ref'], r['no'])} : aucune durée en heures lisible dans le texte")
        h = hrs[0]
        txt = f"Durée légale hebdomadaire au {date} : {_fmt(h)} heures, selon {label(r['ref'], r['no'])}" + (f" (remplace {r['remplace']})" if r["remplace"] else "") + "."
        return ToolResult("duree_legale", {"date": date}, True, txt, {"heures_par_semaine": h, "article": label(r["ref"], r["no"])}, [self._src(r)])

    def heures_supplementaires_max(self, date: str | None = None) -> ToolResult:
        date = _date(date or self.today.isoformat()).isoformat()
        dl = self.duree_legale(date)
        r31 = self._rule(LAW, "31", date)
        pct = [q.value for q in extract_quantities(r31["content"]) if q.unit == "%"]
        if not pct:
            raise ToolError(f"{label(r31['ref'], r31['no'])} : aucun pourcentage lisible dans le texte")
        h = dl.value["heures_par_semaine"] * pct[0] / 100
        txt = (f"Plafond d'heures supplémentaires au {date} : {_fmt(pct[0])} % de la durée légale ({_fmt(dl.value['heures_par_semaine'])} h) = {_fmt(round(h, 2))} h par semaine, "
               f"selon {label(r31['ref'], r31['no'])} et {dl.value['article']}.")
        return ToolResult("heures_supplementaires_max", {"date": date}, True, txt,
                          {"pourcentage": pct[0], "duree_legale": dl.value["heures_par_semaine"], "heures_max_par_semaine": round(h, 2)},
                          dl.sources + [self._src(r31)])

    def conge_annuel(self, mois_travailles: float, date: str | None = None) -> ToolResult:
        date = _date(date or self.today.isoformat()).isoformat()
        try:
            n = float(mois_travailles)
        except (TypeError, ValueError):
            raise ToolError("mois_travailles doit être un nombre") from None
        if not 0 <= n <= 12:
            raise ToolError("le plafond du congé s'applique par année de travail : indiquer un nombre de mois entre 0 et 12")
        r = self._rule(LAW, "41", date)
        days = [q for q in extract_quantities(r["content"]) if q.unit == "jour"]
        cap_m = re.search(r"(?:exc[ée]der|d[ée]passer)[^.]{0,40}?", r["content"], re.I)
        if len(days) < 2 or not cap_m:
            raise ToolError(f"{label(r['ref'], r['no'])} : taux par mois et plafond non lisibles dans le texte")
        rate, cap = days[0].value, days[1].value
        if not 0 < rate < cap:
            raise ToolError(f"{label(r['ref'], r['no'])} : valeurs incohérentes lues dans le texte ({rate} ; {cap})")
        raw, total = rate * n, min(rate * n, cap)
        txt = (f"Congé annuel pour {_fmt(n)} mois de travail : {_fmt(rate)} j x {_fmt(n)} = {_fmt(raw)} j, plafonné à {_fmt(cap)} jours calendaires par année de travail "
               f"=> {_fmt(total)} jours, selon {label(r['ref'], r['no'])}.")
        return ToolResult("conge_annuel", {"mois_travailles": n, "date": date}, True, txt,
                          {"jours_par_mois": rate, "plafond_jours": cap, "jours_acquis": total, "plafond_atteint": raw >= cap}, [self._src(r)])

    def periode_essai(self, date: str | None = None) -> ToolResult:
        date = _date(date or self.today.isoformat()).isoformat()
        out, srcs = {}, []
        for lang in ("fr", "ar"):
            try:
                r = self._rule(LAW, "18", date, lang)
            except ToolError:
                continue
            vals = sorted(values_by_unit(r["content"]).get("mois", set()))
            out[lang] = vals
            srcs.append(self._src(r))
        if not out:
            raise ToolError("article 18 introuvable dans la base")
        div = len(out) == 2 and out["fr"] != out["ar"]
        fr = " et ".join(_fmt(v) for v in out.get("fr", [])) or "?"
        ar = " et ".join(_fmt(v) for v in out.get("ar", [])) or "?"
        txt = f"Période d'essai (art. 18, au {date}) : édition française {fr} mois ; édition arabe {ar} mois."
        if div:
            txt += (" Les deux éditions diffèrent : les deux sont données, la confiance est réduite et aucun texte réglant ce désaccord n'a été trouvé "
                    "dans le corpus (absence de preuve) ; vérifier sur le Journal officiel.")
        return ToolResult("periode_essai", {"date": date}, True, txt, {"fr_mois": out.get("fr", []), "ar_mois": out.get("ar", []), "divergence_fr_ar": div}, srcs)

    def version_en_vigueur(self, ref: str, article: str, date: str | None = None) -> ToolResult:
        date = _date(date or self.today.isoformat()).isoformat()
        no = canon_no(str(article))
        info = self.kb.version_at(ref, no, date, "fr")
        st = info["status"]
        txt = f"{label(ref, no)} au {date} : {st.replace('_', ' ')}"
        if info["version"]:
            txt += f", version du {info['version']['valid_from']}"
        if info["remplacee_depuis"]:
            txt += f", remplacée le {info['remplacee_depuis']}"
        if info["abroge_par"]:
            txt += f", abrogé le {info['abroge_par']['depuis']} par {label(info['abroge_par']['texte'])}"
        if info["regle_actuelle"]:
            txt += ", règle actuelle : " + ", ".join(label(a, b) for a, b in info["regle_actuelle"])
        return ToolResult("version_en_vigueur", {"ref": ref, "article": no, "date": date}, True, txt + ".",
                          {k: info[k] for k in ("status", "remplacee_depuis", "abroge_par", "regle_actuelle", "divergence_fr_ar")})

    # ------------------------------------------------------------------ registre (schémas au format « function calling »)
    def _register(self) -> None:
        D = {"type": "string", "description": "date ISO AAAA-MM-JJ"}
        defs = [
            (self.anciennete, "Calcule l'ancienneté entre deux dates (années, mois, jours).", {"date_debut": D, "date_fin": D}, ["date_debut"]),
            (self.duree_legale, "Durée légale hebdomadaire du travail en vigueur à une date (lue dans la loi 90-11 ou le texte qui l'a remplacée).", {"date": D}, []),
            (self.heures_supplementaires_max, "Plafond hebdomadaire d'heures supplémentaires à une date (pourcentage de la durée légale).", {"date": D}, []),
            (self.conge_annuel, "Congé annuel acquis pour un nombre de mois de travail dans l'année (taux et plafond lus dans la loi).",
             {"mois_travailles": {"type": "number", "description": "mois de travail effectif, entre 0 et 12"}, "date": D}, ["mois_travailles"]),
            (self.periode_essai, "Durée maximale de la période d'essai selon les éditions française et arabe de l'article 18.", {"date": D}, []),
            (self.version_en_vigueur, "Statut et version d'un article de loi à une date.",
             {"ref": {"type": "string", "description": "ex. loi:90-11"}, "article": {"type": "string"}, "date": D}, ["ref", "article"]),
        ]
        for fn, desc, props, req in defs:
            self.registry[fn.__name__] = (fn, {"type": "function", "function": {
                "name": fn.__name__, "description": desc,
                "parameters": {"type": "object", "properties": props, "required": req, "additionalProperties": False}}})

    def schemas(self) -> list[dict]:
        return [s for _, s in self.registry.values()]

    def call(self, name: str, args: dict | None = None, default_date: str | None = None) -> ToolResult:
        args = dict(args or {})
        if name not in self.registry:
            return ToolResult(name, args, False, error=f"outil inconnu : {name} (liste fermée : {', '.join(self.registry)})")
        fn, schema = self.registry[name]
        props = schema["function"]["parameters"]["properties"]
        unknown = set(args) - set(props)
        if unknown:
            return ToolResult(name, args, False, error=f"arguments inconnus : {', '.join(sorted(unknown))}")
        if default_date and "date" in props and not args.get("date"):
            args["date"] = default_date
        try:
            return fn(**args)
        except ToolError as e:
            return ToolResult(name, args, False, error=str(e))
        except TypeError as e:
            return ToolResult(name, args, False, error=f"arguments invalides : {e}")

    # ------------------------------------------------------------------ déclenchement déterministe
    def plan(self, question: str, date_ref: str) -> list[tuple[str, dict]]:
        q = digits_ascii(question.lower())
        calls: list[tuple[str, dict]] = []
        mois = re.search(r"(\d+(?:[.,]\d+)?)\s*mois", q)
        if re.search(r"cong[ée]|vacances|إجازة|عطلة", q) and mois and not re.search(r"p[ée]riode d'essai|مدة التجربة", q):
            calls.append(("conge_annuel", {"mois_travailles": float(mois.group(1).replace(",", ".")), "date": date_ref}))
        if re.search(r"heures? suppl[ée]mentaires?|heures? sup\b|ساعات اضافية", q):
            calls.append(("heures_supplementaires_max", {"date": date_ref}))
        elif re.search(r"dur[ée]e l[ée]gale|dur[ée]e (?:hebdomadaire )?du travail|heures? par semaine|المدة القانونية", q):
            calls.append(("duree_legale", {"date": date_ref}))
        if re.search(r"p[ée]riode d'essai|فترة التجربة|مدة التجربة", q):
            calls.append(("periode_essai", {"date": date_ref}))
        dates = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", q)
        if len(dates) == 2 and re.search(r"anciennet|depuis|entre", q):
            calls.append(("anciennete", {"date_debut": min(dates), "date_fin": max(dates)}))
        return calls[:MAX_CALLS]

    def run_plan(self, question: str, date_ref: str) -> list[ToolResult]:
        return [self.call(n, a, default_date=date_ref) for n, a in self.plan(question, date_ref)]


# ---------------------------------------------------------------------- le modèle choisit l'outil (function calling)
SYSTEM_TOOLS = ("Tu aides à répondre à des questions sur le droit du travail algérien. Tu disposes d'outils de calcul et de consultation. "
                "Appelle un outil seulement si la question demande un calcul ou une valeur datée ; n'invente aucun argument ; "
                "si aucun outil ne convient, réponds exactement : AUCUN_OUTIL.")


def run_native(llm: Any, box: ToolBox, question: str, date_ref: str) -> list[ToolResult]:
    """Un tour de function calling : le modèle écrit la DEMANDE (nom + arguments), le programme l'exécute. +1 appel au modèle.
    Non testé contre le service réel dans le dépôt (tests avec faux modèle) : à essayer une fois avec `python scripts/ask.py --tools native`."""
    msg = llm.chat([{"role": "system", "content": SYSTEM_TOOLS},
                    {"role": "user", "content": f"Date de référence : {date_ref}\nQuestion : {question}"}], tools=box.schemas())
    out: list[ToolResult] = []
    for c in (msg.get("tool_calls") or [])[:MAX_CALLS]:
        fn = c.get("function", {})
        try:
            args = json.loads(fn.get("arguments") or "{}")
        except json.JSONDecodeError:
            out.append(ToolResult(fn.get("name", "?"), {}, False, error="arguments non lisibles (JSON invalide)"))
            continue
        out.append(box.call(fn.get("name", ""), args, default_date=date_ref))
    return out


def tool_notes(results: list[ToolResult]) -> list[str]:
    """Phrases jointes aux notes du contexte : le modèle les reprend telles quelles (le chiffre vient du programme)."""
    notes = []
    for r in results:
        if r.ok:
            notes.append(f"RÉSULTAT D'OUTIL {r.name} (calculé par le programme, à reprendre tel quel) : {r.text}")
        else:
            notes.append(f"OUTIL {r.name} indisponible : {r.error} ; ne pas inventer la valeur")
    return notes
