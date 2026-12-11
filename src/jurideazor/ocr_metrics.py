"""Semaine 5 - Taux d'erreur de l'OCR : mesure ALIGNÉE par ligne (insensible à l'ordre des colonnes).

Problème constaté en semaine 4 : `ae.error_rates` compare TOUTE la page OCR à TOUTE la transcription, d'un bloc (distance de Levenshtein globale).
Sur une page à deux colonnes l'OCR lit les colonnes dans un autre ordre et contient du texte que la transcription ne reprend pas :
la distance explose (CER 91,2 %, WER 113,5 %) alors que presque chaque ligne est lue correctement. Ce chiffre ne mesure pas la qualité
de la reconnaissance des caractères : il mesure surtout l'ordre de lecture.

Mesure alignée : pour CHAQUE ligne de la transcription manuelle, on cherche dans le texte OCR de la page la portion qui lui ressemble le plus
(distance d'édition minimale entre la ligne et n'importe quelle sous-chaîne de l'OCR : algorithme de Sellers). L'ordre et le texte en trop
n'ont plus d'effet. CER aligné = somme des distances / somme des longueurs des lignes ; WER aligné : même calcul sur des suites de mots.
On garde et on publie les DEUX mesures : la globale (pour mémoire) et l'alignée (la bonne mesure de la reconnaissance).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from jurideazor.arabic_entry import _letters, normalize


def approx_substring_distance(pattern: Sequence, text: Sequence) -> int:
    """Distance d'édition minimale entre `pattern` et une sous-séquence CONTIGUË de `text` (Sellers). Fonctionne sur des caractères ou des mots."""
    m = len(pattern)
    if m == 0:
        return 0
    prev = list(range(m + 1))
    best = prev[m]
    for c in text:
        cur = [0] * (m + 1)
        for i in range(1, m + 1):
            cur[i] = min(prev[i] + 1, cur[i - 1] + 1, prev[i - 1] + (pattern[i - 1] != c))
        best = min(best, cur[m])
        prev = cur
    return best


@dataclass
class LineScore:
    text: str
    chars: int
    char_errors: int
    words: int
    word_errors: int

    @property
    def cer(self) -> float:
        return self.char_errors / max(1, self.chars)


def aligned_error_rates(ocr: str, truth: str, min_chars: int = 15) -> dict:
    """CER et WER alignés par ligne. Les lignes de la vérité de moins de `min_chars` lettres sont ignorées (titres, numéros : trop courtes pour s'aligner)."""
    ocr_chars = _letters(ocr)
    ocr_words = normalize(ocr).split()
    lines: list[LineScore] = []
    for raw in truth.splitlines():
        ch = _letters(raw)
        if len(ch) < min_chars:
            continue
        wd = normalize(raw).split()
        lines.append(LineScore(raw.strip(), len(ch), approx_substring_distance(ch, ocr_chars), len(wd), approx_substring_distance(wd, ocr_words)))
    tc, tw = sum(l.chars for l in lines), sum(l.words for l in lines)
    return {"lignes": len(lines), "chars_verite": tc, "mots_verite": tw,
            "cer_aligne": sum(l.char_errors for l in lines) / max(1, tc),
            "wer_aligne": sum(l.word_errors for l in lines) / max(1, tw),
            "lignes_exactes": sum(1 for l in lines if l.char_errors == 0),
            "pires_lignes": sorted(lines, key=lambda l: -l.cer)[:5], "detail": lines}
