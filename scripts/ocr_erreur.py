"""Semaine 4 - Taux d'erreur de l'OCR arabe sur UNE page transcrite à la main (demandé en semaine 2).

1. Transcrire à la main (depuis l'image du PDF, sans copier l'OCR) la page choisie dans eval/ocr_ar_page_verite.txt.
2. python scripts/ocr_erreur.py [--page 4]  -> docs/preuves/ocr_erreur_ar.md
Mesures : CER (caractères), WER (mots), taux d'erreur sur les NOMBRES (les chiffres comptent plus que les lettres dans un texte de loi)
et nombres à chiffres inversés (ex. « 21 » lu à la place de « 12 »). Comparaison sans voyelles brèves, chiffres arabes-indiens = 0-9.
"""
import argparse

from jurideazor import arabic_entry as ae
from jurideazor.config import ROOT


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
    out = ["# Taux d'erreur de l'OCR arabe sur une page transcrite à la main", "",
           f"Page {args.page} du PDF `A1990017.pdf`, vérité = `{args.verite}` (transcription manuelle, hors OCR). Texte OCR comparé : état final de `data/text/ar/1990/A1990017.txt`.", "",
           "| Mesure | Valeur |", "|---|---|",
           f"| CER (erreurs de caractères / {r['chars_verite']} caractères de la vérité) | **{100 * r['cer']:.1f} %** |",
           f"| WER (mots) | {100 * r['wer']:.1f} % |",
           f"| Taux d'erreur sur les nombres ({r['nombres_verite']} nombres dans la vérité, {r['nombres_ocr']} dans l'OCR) | **{100 * r['der']:.1f} %** |",
           f"| Nombres de la vérité retrouvés à l'identique dans l'OCR | {r['nombres_exacts']} / {r['nombres_verite']} |",
           f"| Nombres à chiffres inversés (ex. 21 au lieu de 12) | {r['chiffres_inverses']} |", "",
           "Un seul échantillon (une page) : il donne un ordre de grandeur, pas une garantie pour tout le document."]
    (ROOT / "docs/preuves/ocr_erreur_ar.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
