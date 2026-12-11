"""Semaine 5 - Fermer l'arabe : porte de contrôle avant de dire « 158/158 » -> docs/preuves/arabe_s05.md.

  python scripts/arabe_cloture.py            # écrit le rapport ; code de sortie 1 s'il reste un point bloquant

Ce que demande l'enseignant (retour de la semaine 4, priorité n° 3) :
  - les 13 articles saisis DEPUIS LA PAGE DU JO (n° de page, « saisie manuelle », relus par un AUTRE membre) ou marqués « source illisible » ;
  - 145/158 en automatique conservés, et le total exact (158) après la saisie manuelle ;
  - l'article 18 arabe contrôlé (sinon le saisir d'abord depuis la page du JO) ;
  - le CER et le WER de l'OCR sur une page transcrite à la main (scripts/ocr_erreur.py).

Ce script ne remplace PAS la relecture : il vérifie que la relecture est tracée (nom réel, différent du saisisseur, page confirmée),
et il signale en priorité les articles dont les nombres diffèrent entre le français et l'arabe saisi.
Nouvelle clé facultative dans data/saisie_manuelle_ar.yaml : `page_confirmee: true` (le relecteur a vu la page du JO sur le PDF ;
les n° de page de la semaine 4 sont une ESTIMATION « page du PDF + 560 », cf. docs/preuves/arabe_s04.md).
"""
import json
import sys

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT
from jurideazor.reasoning.facts import numerals_signature
from jurideazor.reasoning.rules import incompatibles


def main() -> int:
    entries = ae.load_entries(ROOT / ae.YAML_PATH)
    fr, auto_ar = ae.load_articles(ROOT)                          # articles FR ; AR automatiques (data/articles/90-11.jsonl)
    manual = {str(e["article"]): e for e in entries}
    blocking, warnings = [], []
    blocking += [f"validation : {e}" for e in ae.validate_entries(entries)]

    auto_nos = {str(n) for n in auto_ar}
    fr_nos = {str(n) for n in fr}
    expected = {str(i) for i in range(1, 159)}                   # la loi 90-11 compte 158 articles dans sa version initiale (cahier des charges)
    covered = auto_nos | {n for n, e in manual.items() if e.get("statut") == "saisie_manuelle"}
    illisibles = {n for n, e in manual.items() if e.get("statut") == "source_illisible"}
    missing = sorted(expected - covered - illisibles, key=lambda x: (len(x), x))
    if missing:
        blocking.append(f"{len(missing)} article(s) arabe(s) ni automatiques, ni saisis, ni déclarés illisibles : {', '.join(missing)}")
    total = len(covered) + len(illisibles)

    import sqlite3
    from jurideazor.config import load_config
    diff_db = ae.db_differences(sqlite3.connect(load_config()["paths"]["db"]), ae.manual_rows(ROOT))
    if diff_db:
        blocking.append(f"la BASE contient encore l'ancien texte OCR pour {len(diff_db)} article(s) saisi(s) à la main ({', '.join(n for n, _ in diff_db)}) : "
                        "lancer python scripts/arabe_vers_base.py puis committer data/jurideazor.sqlite")

    manual_rows_n = ae.manual_rows(ROOT)
    L = ["# Arabe : clôture (semaine 5)", "",
         "| Mesure | Valeur |", "|---|---|",
         f"| Articles de la loi 90-11 dans sa version initiale | {len(expected)} |",
         f"| Édition française extraite | {len(fr_nos & expected)} / {len(expected)} (manque : {', '.join(sorted(expected - fr_nos, key=int)) or 'aucun'} : « Art. 146 » est lu « Art. 148 » par l'OCR, cf. arabe_s04.md) |",
         f"| Arabe **automatique** (OCR) | **{len(auto_nos & expected)} / {len(expected)}** |",
         f"| Arabe **saisi à la main** depuis la page du JO | {sum(1 for e in manual.values() if e.get('statut') == 'saisie_manuelle')} |",
         f"| Arabe déclaré « source illisible » | {len(illisibles)} |",
         f"| Base (`jurideazor.sqlite`) à jour pour les articles saisis à la main | {len(manual_rows_n) - len(diff_db)} / {len(manual_rows_n)} |",
         f"| **Total couvert** (automatique + manuel) | **{len(covered & expected)} / {len(expected)}** |", "",
         "## Les articles saisis à la main : état de la relecture", "",
         "| Art. | Page JO | Page confirmée sur le PDF | Saisi par | Relu par | Chiffres FR / AR saisi | À relire en priorité |", "|---|---|---|---|---|---|---|"]
    for n in sorted(manual, key=lambda x: (len(x), x)):
        e = manual[n]
        s1 = numerals_signature((fr.get(n) or {}).get("content", ""))
        s2 = numerals_signature(e.get("texte") or "")
        diff = bool(s1 or s2) and incompatibles(s1, s2)
        confirmed = bool(e.get("page_confirmee"))
        reviewer_ok = bool(e.get("relu_par")) and not ae.is_placeholder(str(e["relu_par"]))
        if e.get("statut") == "saisie_manuelle" and not confirmed:
            warnings.append(f"art. {n} : numéro de page du JO non confirmé sur le PDF (page_confirmee absent)")
        L.append(f"| {n} | {e.get('page_jo') or '?'} | {'oui' if confirmed else '**non**'} | {e.get('saisi_par') or '—'} | "
                 f"{e.get('relu_par') if reviewer_ok else '**à faire**'} | {s1 or '—'} / {s2 or '—'} | {'**oui : nombres différents**' if diff else ''} |")
        if diff:
            warnings.append(f"art. {n} : nombres FR [{s1}] ≠ AR saisi [{s2}] : relire ce chiffre sur l'image du PDF")

    # article 18 (réponse à la question de la semaine 4)
    a18 = auto_ar.get("18")
    L += ["", "## Article 18 (période d'essai), édition arabe", ""]
    if a18:
        s1 = numerals_signature((fr.get("18") or {}).get("content", ""))
        s2 = numerals_signature(a18["content"])
        L += [f"- L'article 18 arabe fait partie des {len(auto_nos)} articles **automatiques** (provenance : OCR de `A1990017.pdf`).",
              f"- Nombres : FR [{s1}] / AR [{s2}] : {'**divergence**' if incompatibles(s1, s2) else 'cohérents'}.",
              "- Contrôle manuel (à cocher) : le chiffre « (06) » de l'édition arabe a été lu sur l'IMAGE de la page du PDF par ______ le ______ → ☐ confirmé ☐ erreur d'OCR"]
        if incompatibles(s1, s2):
            warnings.append("art. 18 : divergence FR/AR : lire le chiffre arabe sur l'image du PDF avant de parler de « divergence entre éditions » (peut être une erreur d'OCR)")
    else:
        blocking.append("l'article 18 arabe n'est pas dans les 145 articles automatiques : le saisir d'abord depuis la page du JO")
        L += ["- **Absent des articles automatiques** : à saisir depuis la page du JO (data/saisie_manuelle_ar.yaml)."]

    L += ["", "## Erreur de l'OCR", "", "CER / WER sur une page transcrite à la main : voir `docs/preuves/ocr_erreur_ar.md` (mesure alignée par ligne ; la mesure globale de la semaine 4, 91 %, était faussée par l'ordre des colonnes)."]
    L += ["", "## Points bloquants" + (" (aucun)" if not blocking else ""), ""] + [f"- {b}" for b in blocking]
    L += ["", "## Avertissements", ""] + ([f"- {w}" for w in warnings] or ["- aucun"])
    out = ROOT / "docs" / "preuves" / "arabe_s05.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"écrit {out.relative_to(ROOT)}")
    print(f"arabe : {len(auto_nos & expected)}/{len(expected)} automatiques, {len(covered & expected)}/{len(expected)} au total ; {len(blocking)} point(s) bloquant(s), {len(warnings)} avertissement(s)")
    for b in blocking[:6]:
        print("  BLOQUANT :", b)
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
