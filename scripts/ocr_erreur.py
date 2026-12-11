"""Semaine 4 - Taux d'erreur de l'OCR arabe sur UNE page transcrite à la main (demandé en semaine 2).

1. Transcrire à la main (depuis l'image du PDF, sans copier l'OCR) la page choisie dans eval/ocr_ar_page_verite.txt.
2. python scripts/ocr_erreur.py [--page 4]  -> docs/preuves/ocr_erreur_ar.md
Mesures : CER (caractères), WER (mots), taux d'erreur sur les NOMBRES (les chiffres comptent plus que les lettres dans un texte de loi)
et nombres à chiffres inversés (ex. « 21 » lu à la place de « 12 »). Comparaison sans voyelles brèves, chiffres arabes-indiens = 0-9.
Semaine 5 : deux jeux de chiffres. La mesure GLOBALE (page contre page) est faussée par l'ordre des colonnes (CER 91 % en semaine 4) ;
la mesure ALIGNÉE PAR LIGNE (src/jurideazor/ocr_metrics.py) cherche chaque ligne de la transcription dans la page OCR, quel que soit
l'ordre : c'est elle qui mesure la qualité de la reconnaissance.
"""
import argparse
from collections import Counter

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT
from jurideazor.ocr_metrics import aligned_error_rates


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--page", type=int, default=4, help="page du PDF (marqueur <<<PAGE n>>> du texte OCR)")
    ap.add_argument("--verite", default="eval/ocr_ar_page_verite.txt")
    args = ap.parse_args()
    raw = (ROOT / args.verite).read_text(encoding="utf-8")
    truth = "\n".join(l for l in raw.splitlines() if not l.lstrip().startswith("#")).strip()
    if len(truth) < 200:
        raise SystemExit(f"{args.verite} : transcription absente ou trop courte ({len(truth)} caractères). Transcrivez la page à la main puis relancez.")
    ocr = ae.page_text(ROOT, args.page)
    r = ae.error_rates(ocr, truth)
    al = aligned_error_rates(ocr, truth)
    miss = Counter(ae._numbers(truth)) - Counter(ae._numbers(ocr))          # comparaison par ensemble : insensible à l'ordre des colonnes
    missing = sorted(miss.elements(), key=int)
    n_ok = r["nombres_verite"] - len(missing)
    out = ["# Taux d'erreur de l'OCR arabe sur une page transcrite à la main", "",
           f"Page {args.page} du PDF `A1990017.pdf`, vérité = `{args.verite}` (transcription manuelle, hors OCR). Texte OCR comparé : état final de `data/text/ar/1990/A1990017.txt`.", "",
           "## Mesure alignée par ligne (la bonne mesure de la reconnaissance)", "",
           "Chaque ligne de la transcription est cherchée dans la page OCR, quel que soit l'ordre de lecture des colonnes (`ocr_metrics.py`).", "",
           "| Mesure | Valeur |", "|---|---|",
           f"| **CER aligné** ({al['lignes']} lignes, {al['chars_verite']} caractères de la vérité) | **{100 * al['cer_aligne']:.1f} %** |",
           f"| **WER aligné** ({al['mots_verite']} mots) | **{100 * al['wer_aligne']:.1f} %** |",
           f"| Lignes retrouvées sans aucune erreur | {al['lignes_exactes']} / {al['lignes']} |",
           f"| Nombres de la vérité retrouvés dans l'OCR de la page ({r['nombres_verite']} nombres dans la vérité) | **{n_ok} / {r['nombres_verite']} ({100 * n_ok / max(1, r['nombres_verite']):.0f} %)** |",
           f"| Nombres de la vérité absents de l'OCR (un chiffre faux change la règle) | {', '.join(missing) or 'aucun'} |",
           f"| Nombres à chiffres inversés (ex. 21 au lieu de 12) | {r['chiffres_inverses']} |", "",
           "Lignes les plus mal lues :", ""] + [f"- ({100 * l.cer:.0f} % d'erreurs) {l.text[:90]}" for l in al["pires_lignes"]] + [
           "", "## Mesure globale (pour mémoire : NE PAS l'utiliser comme qualité de l'OCR)", "",
           "| Mesure | Valeur |", "|---|---|",
           f"| CER global (page contre page, {r['chars_verite']} caractères) | {100 * r['cer']:.1f} % |",
           f"| WER global | {100 * r['wer']:.1f} % |", "",
           "Pourquoi l'écart : sur une page à deux colonnes l'OCR lit les colonnes dans un autre ordre et contient du texte que la transcription ne reprend pas ; "
           "la distance globale compte tout cela comme des erreurs de caractères. La mesure alignée l'ignore.", "",
           "Un seul échantillon (une page) : il donne un ordre de grandeur, pas une garantie pour tout le document. "
           "La transcription de vérité est supposée exacte : elle doit avoir été relue par un second membre (champ `relu_par` ci-dessous).", "",
           "- Transcrit par : ____________   - Relu par : ____________   - Date : ____________"]
    (ROOT / "docs/preuves/ocr_erreur_ar.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
