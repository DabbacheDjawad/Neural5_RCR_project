"""Semaine 4 - Génère docs/regles.md à partir du CODE (rules.py) : la documentation ne peut pas être périmée.

Contenu : le vocabulaire (prédicat, arité, statut fait / paramètre / dérivé), les règles R1..R16 sous forme SI … ALORS …,
leur strate, leur source juridique, puis un exemple de trace de preuve et un « et si ? » calculés sur la base réelle.
Usage : python scripts/doc_regles.py
"""
from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.engine import Not
from jurideazor.reasoning.legal import Candidate, LegalKB
from jurideazor.reasoning.rules import PREDICATES, build_engine, build_rules
from jurideazor.reasoning.refs import label


def fmt_atom(a):
    return f"{a[0]}({', '.join(str(x) for x in a[1:])})"


def fmt_cond(c, engine):
    if isinstance(c, Not):
        return f"NON {fmt_atom(c.atom)}"
    if engine._is_test(c):
        return f"{c[1]} {c[0]} {c[2]}" if c[0] in ("<", "<=", ">", ">=", "==", "!=") else f"{c[0]}({', '.join(str(x) for x in c[1:])})"
    return fmt_atom(c)


def main():
    eng = build_engine()
    out = ["# Règles de raisonnement (semaine 4)", "",
           "_Fichier généré par `python scripts/doc_regles.py` à partir de `src/jurideazor/reasoning/rules.py` : ne pas modifier à la main._", "",
           "## 1. Principe",
           "Le moteur (`engine.py`) applique des règles **SI … ALORS …** à des **faits** par **chaînage avant** : il unifie les conditions d'une règle avec les faits connus, "
           "ajoute la conclusion comme nouveau fait, et recommence jusqu'à **saturation** (plus rien de nouveau). Chaque fait dérivé garde sa **preuve** "
           "(règle + faits utilisés), ce qui donne la trace affichée par `python scripts/ask.py \"...\" --trace`. "
           "Les règles qui utilisent une **négation par l'échec** (NON …) sont rangées par **strates** : on finit de calculer ce qu'elles nient avant de les appliquer.", "",
           "Le modèle de langage ne décide jamais quelle version d'un article est en vigueur : les **règles** le décident, le modèle **rédige** à partir du dossier qu'elles produisent, "
           "puis `verify.py` contrôle la réponse (citations, nombres, articles abrogés).", "",
           "## 2. Vocabulaire", "", "| Prédicat | Arité | Statut | Sens |", "|---|---|---|---|"]
    for p, (n, st, sens) in PREDICATES.items():
        out.append(f"| `{p}` | {n} | {st} | {sens} |")
    out += ["", "**fait** = donné par la base de données (semaine 3) · **paramètre** = change à chaque question (date, articles retrouvés) · **dérivé** = conclu par une règle.", "",
            "## 3. Les règles", ""]
    for r in sorted(build_rules(), key=lambda r: (r.stratum, int(r.name.split()[0][1:]))):
        out += [f"### {r.name} (strate {r.stratum})", "", "```", "SI   " + "\n  ET ".join(fmt_cond(c, eng) for c in r.body), f"ALORS {fmt_atom(r.head)}", "```"]
        if r.doc:
            out += ["", f"_Principe_ : {r.doc}"]
        out += [f"", f"_Phrase de trace_ : « {r.template} »", ""]
    cfg = load_config()
    legal = LegalKB.from_cfg(cfg)
    if legal.ready:
        out += ["## 4. Exemple : article 22 de la loi 90-11 (durée légale du travail)", ""]
        for date in ("2026-11-28", "1995-01-01"):
            d = legal.analyse([Candidate("loi:90-11", "22")], date)
            out += [f"### Question posée au {date}", ""]
            out += [f"- passages retenus : {', '.join(label(i.ref, i.no) + ' [' + i.origin + ']' for i in d.items) or 'aucun'}"]
            out += [f"- écartés : {'; '.join(label(r, n) + ' — ' + w for r, n, w in d.excluded) or 'aucun'}"]
            out += ["", "Trace des règles :", ""] + [f"1. {t}" for t in d.trace] + [""]
            if d.proofs:
                k = next(iter(d.proofs))
                out += ["Preuve détaillée de la première conclusion :", "", "```"] + d.proofs[k] + ["```", ""]
        d = legal.analyse([Candidate("loi:90-11", "22")], "2026-11-28")
        w = d.kb.what_if(remove=[("date_ref", "2026-11-28")], add=[("date_ref", "1995-01-01")])
        out += ["### « Et si… ? » : on remplace la date 2026-11-28 par 1995-01-01 et on recalcule", "",
                "Conclusions qui disparaissent :", ""] + [f"- `{fmt_atom(f)}`" for f in sorted(w.lost, key=str) if f[0] in ("abrogue", "regle_actuelle", "consulter_texte", "pas_encore_en_vigueur")] + [
                "", "Conclusions qui apparaissent :", ""] + [f"- `{fmt_atom(f)}`" for f in sorted(w.gained, key=str) if f[0] in ("applicable", "evolution_ulterieure") and f[2:4] == ("loi:90-11", "22")] + [""]
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/regles.md").write_text("\n".join(out), encoding="utf-8")
    print("docs/regles.md écrit :", len(out), "lignes")


if __name__ == "__main__":
    main()
