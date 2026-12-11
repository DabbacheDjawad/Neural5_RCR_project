"""Extraction des modifications d'une loi à partir des textes modificatifs (semaine 3).

Un texte modificatif (ex. ordonnance 96-21) contient des articles du type :
    « Art. 7. — L'article 44 de la loi n° 90-11 ... est modifié, complété et rédigé comme suit :
      "Art. 44. — <nouveau texte>" »
    « Art. 3. — Les dispositions de la loi ... sont complétées par un article 12 bis rédigé comme suit : ... »
    « Art. 8. — Toutes dispositions contraires ... sont abrogées notamment les articles 22 à 26 de la loi n° 90-11 »

Ce module transforme ces phrases en opérations structurées :
    Operation(source_article="7", action="modifie", target="44", new_text="Art. 44. — ...")
action ∈ {modifie, complete, cree, abroge}
  - modifie : l'article cible est réécrit (nouvelle version = new_text)
  - complete : l'article cible existant reçoit un ajout (alinéa, paragraphe)
  - cree : un nouvel article est inséré (12 bis, 73-1 ...)
  - abroge : l'article cible n'est plus en vigueur

Fonctions pures (sans base de données) : testées dans tests/test_week3.py.
Les textes viennent de l'OCR : les motifs tolèrent les défauts courants (« Art, 73-3 », « 9] », « ler »).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Numéro d'article : 12, 12 bis, 73-4, 52 ter
NUM = r"\d{1,3}(?:\s*-\s*\d{1,2})?(?:\s*(?:bis|ter|quater))?"
# Début d'un article du texte modificatif (en début de ligne)
# (un article cité entre guillemets « Art. 44. — » n'est PAS un article du texte modificatif)
# Tolère « Art. 6. 'arti… » (tiret perdu par l'OCR) et « Art. 11. » seul sur sa ligne.
SRC_ART = re.compile(r"(?m)^[^\w«\"“”']{0,4}(?:Article|Art)[\s.,]*(\d{1,3}|ler|1er)\s*[.,:]?\s*"
                     r"(?:[-—–]|(?=\W{0,3}[LlIi]?\W?\s*arti)|$)")
# En-tête d'un article cité entre guillemets : « Art. 44. — » / "Art. 9]. —" / « Art.73-1 —
QUOTED_HEAD = re.compile(r"[«\"“”']\s*Art[\s.,]*(" + NUM + r")\s*[\].]?\s*[.,]?\s*[-—–]", re.I)
QUOTE_OPEN = re.compile(r"[«\"“]")


@dataclass
class Operation:
    source_article: str          # article du texte modificatif (ex. "7")
    action: str                  # modifie | complete | cree | abroge
    target: str                  # article de la loi visée (ex. "44", "12 bis")
    new_text: str = ""           # texte introduit (vide pour abroge)
    evidence: str = ""           # phrase d'origine (pour la trace et la vérification)
    notes: list[str] = field(default_factory=list)


def norm_num(s: str) -> str:
    """'12bis' -> '12 bis' ; '73 - 4' -> '73-4' ; '9]' -> '9'."""
    s = s.replace("]", "").strip().lower()
    s = re.sub(r"\s*-\s*", "-", s)
    s = re.sub(r"(\d)\s*(bis|ter|quater)", r"\1 \2", s)
    return re.sub(r"\s+", " ", s)


def expand_numbers(spec: str) -> list[str]:
    """'73-1, 73-2, 73-3' -> [...] ; '22 à 26' -> ['22'..'26'] ; '52 bis' -> ['52 bis']."""
    spec = spec.replace(" et ", ", ")
    m = re.fullmatch(r"\s*(\d{1,3})\s*à\s*(\d{1,3})\s*", spec)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return [str(i) for i in range(a, b + 1)] if 0 < b - a < 40 else []
    return [norm_num(x) for x in re.findall(NUM, spec)]


def split_source_articles(body: str) -> list[tuple[str, str]]:
    """Découpe le corps d'un texte modificatif en (numéro d'article, texte)."""
    marks = list(SRC_ART.finditer(body))
    out = []
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(body)
        no = "1" if m.group(1) in ("ler", "1er") else m.group(1)
        out.append((no, body[m.start():end]))
    return out


def _quoted_text(chunk: str) -> str:
    """Texte introduit : depuis le premier guillemet ouvrant jusqu'à la fin du morceau."""
    m = QUOTE_OPEN.search(chunk)
    if not m:
        m2 = re.search(r"comme suit\s*:|ainsi conçu\s*:", chunk)
        if not m2:
            return ""
        txt = chunk[m2.end():]
    else:
        txt = chunk[m.start():]
    txt = re.sub(r"\s+", " ", txt).strip(" «»\"“”'")
    return txt


def parse_source_article(no: str, chunk: str, law: str, about_law: bool = False) -> list[Operation]:
    """Opérations contenues dans UN article d'un texte modificatif, pour la loi `law` (ex. '90-11').

    about_law : le texte modificatif dans son ensemble porte sur cette loi (son article 1er la cite).
    """
    flat = re.sub(r"\s+", " ", chunk)
    ops: list[Operation] = []
    law_rx = law.replace("-", r"\s*[-:]\s*")
    mentions_law = about_law or re.search(r"loi\s*n\W*\s*" + law_rx, flat) or "susvisée" in flat

    # 1) Abrogation : « sont abrogées notamment les articles 22 à 26 de la loi n° 90-11 »
    m = re.search(r"abrog\w*[^.]{0,80}?articles?\s+(" + NUM + r"(?:\s*(?:à|,|et)\s*" + NUM + r")*)", flat, re.I)
    if m and re.search(law_rx, flat):
        for t in expand_numbers(m.group(1)):
            ops.append(Operation(no, "abroge", t, evidence=m.group(0)))
        return ops

    # 2) Création : « complétées par un article 12 bis » / « par les articles 73-1, 73-2 ... » / « inséré ... un article 52 bis »
    m = re.search(r"(?:complét\w*\s+par|inséré\w*[^.]{0,60}?)\s*(?:un|les|l')?\s*articles?\s+("
                  + NUM + r"(?:\s*(?:,|et)\s*" + NUM + r")*)", flat, re.I)
    if m and mentions_law:
        targets = expand_numbers(m.group(1))
        texts = _split_quoted_articles(chunk, targets)
        for t in targets:
            ops.append(Operation(no, "cree", t, new_text=texts.get(t, ""), evidence=m.group(0)))
        return ops

    # 2 bis) Changement de terme dans une liste d'articles :
    # « Il est ajouté chaque fois après le terme convention collective, le terme accord collectif aux articles 115, 116 ... »
    m = re.search(r"(?:ajouté|remplacé).{0,160}?aux\s+articles\s+(" + NUM + r"(?:\s*(?:,|et)\s*" + NUM + r")*)", flat, re.I)
    if m and mentions_law:
        for t in expand_numbers(m.group(1)):
            ops.append(Operation(no, "complete", t, new_text="", evidence=m.group(0),
                                 notes=["changement de terme (texte de l'article non réécrit)"]))
        return ops

    # 3) Modification / complément d'un article existant : « L'article 44 de la loi ... est modifié ... »
    m = re.search(r"l.\s*article\s+(" + NUM + r")[^.]{0,160}?est\s+(modifi\w*|complét\w*)", flat, re.I)
    target = norm_num(m.group(1)) if m else None
    verb = m.group(2).lower() if m else None
    if not m:  # OCR a perdu le numéro dans la phrase : on le reprend dans l'en-tête cité « Art. 42. — »
        m2 = re.search(r"est\s+(modifi\w*|complét\w*)[^.]{0,80}?(?:rédigé|comme suit)", flat, re.I)
        q = QUOTED_HEAD.search(chunk)
        if m2 and q and mentions_law:
            target, verb = norm_num(q.group(1)), m2.group(1).lower()
    if target and verb and mentions_law:
        action = "modifie" if verb.startswith("modifi") or "rédigé comme suit" in flat and "modifi" in flat else "complete"
        op = Operation(no, action, target, new_text=_quoted_text(chunk), evidence=(m or m2).group(0))
        q = QUOTED_HEAD.search(chunk)
        if q and norm_num(q.group(1)) != target:
            op.notes.append(f"en-tête cité Art. {norm_num(q.group(1))} ≠ cible {target} : à vérifier")
        ops.append(op)
    return ops


def _split_quoted_articles(chunk: str, targets: list[str]) -> dict[str, str]:
    """Pour « complétée par les articles 73-1 … 73-6 », associe chaque numéro à son texte cité."""
    heads = list(QUOTED_HEAD.finditer(chunk))
    out = {}
    for k, h in enumerate(heads):
        end = heads[k + 1].start() if k + 1 < len(heads) else len(chunk)
        t = norm_num(h.group(1))
        out[t] = re.sub(r"\s+", " ", chunk[h.start():end]).strip(" «»\"“”'")
    if len(targets) == 1 and targets[0] not in out:
        out[targets[0]] = _quoted_text(chunk)
    return out


def parse_amendments(body: str, law: str = "90-11") -> list[Operation]:
    """Toutes les opérations d'un texte modificatif sur la loi `law`."""
    arts = split_source_articles(body)
    law_rx = law.replace("-", r"\s*[-:]\s*")
    head = re.sub(r"\s+", " ", arts[0][1]) if arts else ""
    about_law = bool(re.search(r"loi\s*n\W*\s*" + law_rx, head))  # « Article 1er. — … la loi n° 90-11 »
    ops = []
    for no, chunk in arts:
        ops += parse_source_article(no, chunk, law, about_law)
    return ops
