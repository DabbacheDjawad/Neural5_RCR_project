# Taux d'erreur de l'OCR arabe sur une page transcrite à la main

Page 4 du PDF `A1990017.pdf`, vérité = `eval/ocr_ar_page_verite.txt` (transcription manuelle, hors OCR). Texte OCR comparé : état final de `data/text/ar/1990/A1990017.txt`.

| Mesure | Valeur |
|---|---|
| CER (erreurs de caractères / 2325 caractères de la vérité) | **91.2 %** |
| WER (mots) | 113.5 % |
| Taux d'erreur sur les nombres (17 nombres dans la vérité, 58 dans l'OCR) | **264.7 %** |
| Nombres de la vérité retrouvés à l'identique dans l'OCR | 12 / 17 |
| Nombres à chiffres inversés (ex. 21 au lieu de 12) | 0 |

Un seul échantillon (une page) : il donne un ordre de grandeur, pas une garantie pour tout le document.