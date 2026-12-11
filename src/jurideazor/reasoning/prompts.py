"""Consignes données au modèle (semaine 4, cours « RAG » : la consigne en cinq couches).

Cinq couches : rôle · règles · passages · question · format.
- SYSTEM_V1 : version 1, volontairement vague (sert de point de comparaison dans le rapport).
- SYSTEM_V2 : version 2, règles explicites. Chaque règle ferme une porte à une erreur observée :
    règle 1 -> réponse de mémoire (hallucination)      règle 2 -> citation absente ou inventée
    règle 3 -> article abrogé présenté comme actuel     règle 4 -> mauvaise version dans le temps
    règle 5 -> divergence FR/AR passée sous silence     règle 6 -> conflit entre textes
    règle 7 -> réponse inventée quand le corpus ne dit rien
Limite du quota : un appel doit rester sous ~4 000 jetons (consigne du module) ; les passages sont coupés en conséquence.
"""
from __future__ import annotations

import re
from typing import Iterable

from jurideazor.reasoning.refs import ContextItem, REFUS, label

SYSTEM_V1 = ("Tu es un assistant juridique. Réponds à la question de l'utilisateur à l'aide des articles fournis.")

SYSTEM_V2 = f"""Tu es l'assistant juridique Jurideazor, spécialisé dans le droit du travail algérien (loi 90-11 et textes associés).
Réponds UNIQUEMENT à partir des passages fournis.
Règles :
1. Appuie-toi uniquement sur les passages. N'ajoute aucun chiffre, délai, montant, nom ou numéro d'article qui n'y figure pas.
2. Cite chaque affirmation avec l'article qui la soutient, entre crochets, en recopiant EXACTEMENT l'en-tête du passage, par exemple [loi 90-11 art. 33]. Même si tu réponds en arabe, la citation reste en français comme dans l'en-tête.
3. Un passage ou une note qui indique « ABROGÉ » n'est plus la règle : ne le présente jamais comme actuel ; utilise la règle qui le remplace.
4. Respecte la date de référence : n'utilise que les versions en vigueur à cette date, et signale ce qui a changé ensuite quand les notes l'indiquent.
5. Si les notes signalent une divergence entre les éditions française et arabe, donne les DEUX valeurs en les attribuant à chaque édition (l'édition arabe est l'édition originale, la française une traduction), signale l'écart, indique que la confiance est réduite et qu'aucun texte réglant ce désaccord n'a été trouvé, et renvoie au Journal officiel. Ne choisis jamais une édition en silence.
6. En cas de contradiction entre deux passages, suis l'ordre de priorité indiqué dans les notes.
7. Si les passages ne permettent pas de répondre, écris exactement : « {REFUS['fr']} » (en arabe : « {REFUS['ar']} »).
Format : réponds dans la langue de la question, en 6 phrases au plus, sans introduction."""

DISCLAIMER = "Information juridique tirée du Journal officiel ; elle ne remplace pas l'avis d'un avocat."


def estimate_tokens(text: str) -> int:
    """Estimation prudente (français et arabe) : 1 jeton ≈ 3 caractères."""
    return len(text) // 3 + 1


def clip(text: str, max_chars: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    end = max(cut.rfind(". "), cut.rfind("; "), cut.rfind(" — "))
    return (cut[:end + 1] if end > max_chars * 0.5 else cut.rsplit(" ", 1)[0]) + " […]"


def build_messages(question: str, items: Iterable[ContextItem], notes: Iterable[str] = (), date_ref: str | None = None,
                   version: str = "v2", header: str = "complet", max_chars: int = 900,
                   max_tokens: int = 3500) -> tuple[str, str, list[ContextItem]]:
    """-> (consigne système, message utilisateur, passages réellement envoyés).

    version : « v1 » (consigne vague) ou « v2 » (règles explicites).
    header  : « complet » (référence, date, état en vigueur/abrogé) ou « simple » (référence seulement).
    Les passages sont retirés par la fin de la liste tant que l'appel dépasse max_tokens.
    """
    system = SYSTEM_V1 if version == "v1" else SYSTEM_V2
    items = list(items)
    notes = [n for n in notes if n]

    def render(used: list[ContextItem]) -> str:
        blocs = []
        for it in used:
            head = it.header() if header == "complet" else f"[{label(it.ref, it.no)}]"
            blocs.append(f"{head}\n{clip(it.content, max_chars)}")
        parts = []
        if date_ref and header == "complet":
            parts.append(f"DATE DE RÉFÉRENCE : {date_ref}")
        parts.append("PASSAGES :\n" + ("\n\n".join(blocs) if blocs else "(aucun)"))
        if notes and header == "complet":
            parts.append("NOTES DES RÈGLES :\n" + "\n".join(f"- {n}" for n in notes))
        parts.append(f"QUESTION : {question}")
        return "\n\n".join(parts)

    used = items[:]
    user = render(used)
    while used and estimate_tokens(system) + estimate_tokens(user) > max_tokens:
        used.pop()
        user = render(used)
    return system, user, used
