# Taux d'erreur de l'OCR arabe sur une page transcrite à la main

Page 4 du PDF `A1990017.pdf`, vérité = `eval/ocr_ar_page_verite.txt` (transcription manuelle, hors OCR). Texte OCR comparé : état final de `data/text/ar/1990/A1990017.txt`.

## Mesure alignée par ligne (la bonne mesure de la reconnaissance)

Chaque ligne de la transcription est cherchée dans la page OCR, quel que soit l'ordre de lecture des colonnes (`ocr_metrics.py`).

| Mesure | Valeur |
|---|---|
| **CER aligné** (28 lignes, 2311 caractères de la vérité) | **11.0 %** |
| **WER aligné** (524 mots) | **22.9 %** |
| Lignes retrouvées sans aucune erreur | 8 / 28 |
| Nombres de la vérité retrouvés dans l'OCR de la page (17 nombres dans la vérité) | **15 / 17 (88 %)** |
| Nombres de la vérité absents de l'OCR (un chiffre faux change la règle) | 564, 1410 |
| Nombres à chiffres inversés (ex. 21 au lieu de 12) | 0 |

Lignes les plus mal lues :

- (64 % d'erreurs) الجريدة الرسمية للجمهورية الجزائرية / العدد 17
- (58 % d'erreurs) المادة 16 : يجب على المؤسسات المستخدمة ان تخصص مناصب عمل للاشخاص المعوقين وفق كيفيات تحدد 
- (53 % d'erreurs) أول شوال عام 1410 هـ
- (36 % d'erreurs) المادة 14 : يعتبر عقد العمل المبرم لمدة محدودة خلافا لما تنص عليه أحكام هذا القانون، عقد ع
- (32 % d'erreurs) - عندما يتطلب الأمر من الهيئة المستخدمة اجراء أشغال دورية ذات طابع متقطع

## Mesure globale (pour mémoire : NE PAS l'utiliser comme qualité de l'OCR)

| Mesure | Valeur |
|---|---|
| CER global (page contre page, 2325 caractères) | 91.2 % |
| WER global | 113.5 % |

Pourquoi l'écart : sur une page à deux colonnes l'OCR lit les colonnes dans un autre ordre et contient du texte que la transcription ne reprend pas ; la distance globale compte tout cela comme des erreurs de caractères. La mesure alignée l'ignore.

Un seul échantillon (une page) : il donne un ordre de grandeur, pas une garantie pour tout le document. La transcription de vérité est supposée exacte : elle doit avoir été relue par un second membre (champ `relu_par` ci-dessous).

- Transcrit par : ____________   - Relu par : ____________   - Date : ____________