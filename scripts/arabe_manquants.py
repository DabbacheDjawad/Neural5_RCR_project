"""Semaine 4 - Arabe : liste des articles manquants de l'extraction automatique + état de la saisie manuelle.

  python scripts/arabe_manquants.py            # écrit docs/preuves/arabe_s04.md (et crée data/saisie_manuelle_ar.yaml si absent)
Deux chiffres sont rapportés : AUTOMATIQUE (OCR double passe + nettoyage) et TOTAL AVEC SAISIE MANUELLE (données sourcées, relues, séparées).
"""
from collections import Counter

import yaml

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT


def main():
    fr, ar = ae.load_articles(ROOT)
    total = ae.total_articles(fr, ar)
    miss = ae.missing_ar(fr, ar)
    miss_fr = ae.missing_fr(fr, ar)
    text = (ROOT / ae.AR_TEXT).read_text(encoding="utf-8")
    located = ae.locate(text, ae.numbered(ar))
    y = ROOT / ae.YAML_PATH
    if not y.exists():
        header = ("# Saisie manuelle des articles arabes que l'OCR automatique n'a pas retrouvés (loi 90-11, JO n° 17 du 25/04/1990, édition arabe A1990017.pdf).\n"
                  "# RÈGLES (retour de l'enseignant, 28/11/2026) :\n"
                  "#  - recopier le texte DEPUIS L'IMAGE du PDF, mot à mot ; jamais de mémoire, jamais en traduisant le français ;\n"
                  "#  - noter la page imprimée du Journal officiel (page_jo), son nom (saisi_par), la date ; un AUTRE membre relit (relu_par) ;\n"
                  "#  - statut : a_saisir -> saisie_manuelle (texte recopié et relu)  |  source_illisible (remarque obligatoire : pourquoi) ;\n"
                  "#  - ces articles restent SÉPARÉS de l'extraction automatique : python scripts/arabe_saisie.py les exporte dans data/articles/90-11_ar_manuel.jsonl.\n")
        y.write_text(header + yaml.safe_dump({"articles": ae.template_entries(miss)}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    entries = ae.load_entries(y)
    st = Counter(e.get("statut") for e in entries)
    n_auto = len(ae.numbered(ar))
    n_manual = st.get("saisie_manuelle", 0)
    out = ["# Arabe — articles de la loi 90-11 (JO n° 17/1990, édition arabe)", "",
           "_Généré par `python scripts/arabe_manquants.py` à partir de `data/articles/90-11.jsonl` et du texte OCR `data/text/ar/1990/A1990017.txt`._", "",
           "## 1. Les deux chiffres", "",
           "| Mesure | Articles | Part |", "|---|---|---|",
           f"| Extraction **automatique** (OCR double passe + nettoyage, sans intervention manuelle) | {n_auto} / {total} | {100 * n_auto / total:.1f} % |",
           f"| Saisie manuelle sourcée et relue (`data/articles/90-11_ar_manuel.jsonl`) | {n_manual} | — |",
           f"| Total avec saisie manuelle | {n_auto + n_manual} / {total} | {100 * (n_auto + n_manual) / total:.1f} % |",
           f"| Source illisible (le système répond qu'il ne trouve pas) | {st.get('source_illisible', 0)} | — |",
           f"| Reste à saisir | {st.get('a_saisir', 0) + max(0, len(miss) - len(entries))} | — |", "",
           "Le total avec saisie manuelle n'est **pas** un résultat de l'OCR : les deux chiffres se rapportent séparément.", "",
           f"## 2. Les {len(miss)} articles manquants en arabe", "",
           "| Article | Voisins présents | Pages PDF des voisins | Page JO estimée¹ | Statut de saisie | Fin du texte OCR avant l'article suivant² |", "|---|---|---|---|---|---|"]
    by = {str(e["article"]): e for e in entries}
    for n in miss:
        nb = ae.neighbours(n, located)
        pg = nb["page_apres"] or nb["page_avant"]
        tail = ""
        if nb["pos_apres"]:
            tail = " ".join(text[max(0, nb["pos_apres"] - 160):nb["pos_apres"]].split())[-110:]
        out.append(f"| {n} | {nb['avant']} / {nb['apres']} | {nb['page_avant']} → {nb['page_apres']} | {ae.jo_page_estimate(pg)} | {by.get(str(n), {}).get('statut', 'a_saisir')} | `{tail}` |")
    out += ["", "¹ page du PDF + 560 : déduit de `docs/preuves/verification_pdf.md` (art. 9 et 18 : PDF p. 4 = JO p. 564). **À confirmer sur le PDF** avant de la noter dans `page_jo`.",
            "² ce que l'OCR a produit juste avant le début de l'article suivant : il aide à retrouver l'endroit, il ne doit **pas** être recopié (texte abîmé).", "",
            "## 3. Constat côté français", "",
            f"* Articles absents de l'extraction française : {miss_fr or 'aucun'}." +
            (" L'article 146 existe dans le texte OCR mais y est numéroté « Art. 148 » (le 6 est lu comme un 8) ; l'extraction garde un seul « 148 » et perd le 146. "
             "Même correction à faire avec preuve : lire la page du PDF français." if 146 in miss_fr else ""),
            "* Le dénominateur de 158 articles vient du plus grand numéro trouvé (loi 90-11 : articles 1 à 158).", "",
            "## 4. Taux d'erreur de l'OCR (page transcrite à la main)", "",
            "Voir `docs/preuves/ocr_erreur_ar.md`, produit par `python scripts/ocr_erreur.py` après la transcription manuelle de la page indiquée dans `eval/ocr_ar_page_verite.txt`.", "",
            "## 5. Édition de référence", "", "Voir `docs/edition_reference.md`."]
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/arabe_s04.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
