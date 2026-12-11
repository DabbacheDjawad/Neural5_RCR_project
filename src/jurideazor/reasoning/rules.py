"""Règles juridiques de Jurideazor (semaine 4) et vocabulaire (prédicats).

Chaque règle est une clause « SI … ALORS … » exécutée par engine.Engine. Les strates ordonnent les règles qui
utilisent une négation (une règle ne peut nier que ce qu'une strate inférieure a déjà fini de calculer).
Principes juridiques : voir docs/ontologie.md (§3) et docs/regles.md.
"""
from __future__ import annotations

from jurideazor.reasoning.engine import Engine, Not, Rule
from jurideazor.reasoning.refs import base_no

# prédicat -> (arité = nombre d'arguments, statut, sens)   statuts du cours : fait / paramètre / dérivé
PREDICATES: dict[str, tuple[int, str, str]] = {
    "texte": (6, "fait", "texte(ref, type, numéro, date d'effet, rang, circulaire 0/1)"),
    "article": (2, "fait", "article(ref, no) : article suivi dans la base"),
    "version": (7, "fait", "version(id, ref, no, langue, valable_du, valable_jusqu'au (exclu), statut)"),
    "nombres": (2, "fait", "nombres(id_version, nombres entre parenthèses, ex. '10,12')"),
    "introduit": (2, "fait", "introduit(id_version, texte qui a créé cette version)"),
    "modifie": (3, "fait", "modifie(texte, ref cible, no) : le texte réécrit l'article"),
    "complete": (3, "fait", "complete(texte, ref cible, no) : ajout d'un alinéa ou d'un article"),
    "abroge": (3, "fait", "abroge(texte, ref cible, no)"),
    "repris_dans": (4, "fait", "repris_dans(ref, no, ref2, no2) : la règle abrogée se retrouve ailleurs"),
    "date_ref": (1, "paramètre", "date à laquelle la question se place (aujourd'hui par défaut)"),
    "candidat": (2, "paramètre", "candidat(ref, no) : article retrouvé par la recherche pour la question"),
    "theme": (3, "paramètre", "theme(ref, no, concept) : thème d'un article candidat (lexique de l'ontologie)"),
    "applicable": (4, "dérivé", "applicable(id_version, ref, no, langue) : version en vigueur à date_ref"),
    "existe": (2, "dérivé", "existe(ref, no) : l'article existe déjà à date_ref"),
    "abrogue": (4, "dérivé", "abrogue(ref, no, texte abrogeant, date d'effet)"),
    "evolution_ulterieure": (5, "dérivé", "evolution_ulterieure(ref, no, date, texte, genre) : changement après date_ref"),
    "pas_encore_en_vigueur": (1, "dérivé", "pas_encore_en_vigueur(ref) : le texte prend effet après date_ref"),
    "valeur_indicative": (1, "dérivé", "valeur_indicative(ref) : circulaire = interprétation de l'administration"),
    "lie": (2, "dérivé", "lie(texte, ref cible) : un texte modifie, complète ou abroge l'autre"),
    "inexistant": (3, "dérivé", "inexistant(ref, no, date) : l'article n'existe pas encore à date_ref"),
    "regle_actuelle": (5, "dérivé", "regle_actuelle(ref, no, ref2, no2) : où lire la règle d'un article abrogé"),
    "divergence_fr_ar": (4, "dérivé", "divergence_fr_ar(ref, no, nombres FR, nombres AR) : éditions FR et AR en désaccord (à vérifier)"),
    "regle_de_l_epoque": (4, "dérivé", "regle_de_l_epoque(ref, no, ref2, no2) : ref2/no2 n'est pas encore en vigueur ; la règle de l'époque se lit dans ref/no"),
    "a_joindre": (3, "dérivé", "a_joindre(ref, no2, no) : article du même numéro de base (12 bis pour 12)"),
    "consulter_texte": (3, "dérivé", "consulter_texte(texte, ref, no) : abrogé sans reprise connue -> lire le texte abrogeant"),
    "confiance_reduite": (3, "dérivé", "confiance_reduite(ref, no, motif) : la réponse sur cet article doit être donnée avec une confiance réduite"),
    "prevaut": (5, "dérivé", "prevaut(ref1, no1, ref2, no2, motif) : en cas de contradiction, 1 l'emporte sur 2"),
}
PARAM_PREDICATES = {p for p, (_, s, _) in PREDICATES.items() if s == "paramètre"}


# ---------- prédicats externes (utilisés dans les corps de règles) ----------
def meme_famille(n1: str, n2: str) -> bool:
    """12 et 12 bis, 73 et 73-4 : même numéro de base, numéros différents."""
    return n1 != n2 and base_no(n1) is not None and base_no(n1) == base_no(n2)


def incompatibles(sig1: str, sig2: str) -> bool:
    """Deux signatures de nombres (« 10,12 » / « 6,12 ») sont incompatibles si elles ont la même taille et diffèrent.

    Prudent : une signature vide (nombres écrits en chiffres seuls) ou de taille différente (nombre perdu à l'OCR)
    ne déclenche rien. Mesuré sur les 144 articles de la 90-11 présents en FR et AR : 4 alertes (art. 18 = divergence
    confirmée sur les PDF ; 101 = « trois (30) ans » dans le texte arabe ; 103 et 142 = faux positifs dus au format des chiffres).
    """
    a = [x for x in sig1.split(",") if x]
    b = [x for x in sig2.split(",") if x]
    return bool(a) and len(a) == len(b) and a != b


BUILTINS = {"meme_famille": meme_famille, "incompatibles": incompatibles}

ANY = "?_"


def build_rules() -> list[Rule]:
    R: list[Rule] = []
    # ================= strate 0 : dates, versions, abrogations =================
    R.append(Rule("R1 version en vigueur", ("applicable", "?V", "?R", "?N", "?L"),
                  [("version", "?V", "?R", "?N", "?L", "?De", "?A", ANY), ("date_ref", "?D"), ("<=", "?De", "?D"), ("<", "?D", "?A")],
                  "au {D}, la version {V} de {R} art. {N} ({L}) est en vigueur (du {De} jusqu'au {A})", 0,
                  "Une version est en vigueur à D si valid_from <= D < valid_to (docs/ontologie.md, règle 1)."))
    R.append(Rule("R2 existence", ("existe", "?R", "?N"),
                  [("version", ANY, "?R", "?N", ANY, "?De", ANY, ANY), ("date_ref", "?D"), ("<=", "?De", "?D")],
                  "l'article {N} de {R} existe au {D} (première version le {De} ou avant)", 0,
                  "Un article n'existe pas avant l'entrée en vigueur de sa première version."))
    R.append(Rule("R3 abrogation", ("abrogue", "?R", "?N", "?T", "?A"),
                  [("abroge", "?T", "?R", "?N"), ("version", ANY, "?R", "?N", ANY, ANY, "?A", "abrogee"), ("date_ref", "?D"), ("<=", "?A", "?D")],
                  "{R} art. {N} est abrogé depuis le {A} par {T} : il ne doit pas être présenté comme actuel", 0,
                  "Un article abrogé n'est jamais présenté comme actuel (docs/ontologie.md, règle 3)."))
    R.append(Rule("R4 modification ultérieure", ("evolution_ulterieure", "?R", "?N", "?De2", "?T", "modification"),
                  [("applicable", ANY, "?R", "?N", "fr"), ("version", "?V2", "?R", "?N", "fr", "?De2", ANY, ANY),
                   ("introduit", "?V2", "?T"), ("date_ref", "?D"), (">", "?De2", "?D")],
                  "la version en vigueur au {D} de {R} art. {N} sera remplacée le {De2} par {T}", 0,
                  "Une réponse datée signale ce qui a changé depuis."))
    R.append(Rule("R5 abrogation ultérieure", ("evolution_ulterieure", "?R", "?N", "?A", "?T", "abrogation"),
                  [("applicable", ANY, "?R", "?N", "fr"), ("abroge", "?T", "?R", "?N"),
                   ("version", ANY, "?R", "?N", "fr", ANY, "?A", "abrogee"), ("date_ref", "?D"), (">", "?A", "?D")],
                  "{R} art. {N}, en vigueur au {D}, sera abrogé le {A} par {T}", 0))
    R.append(Rule("R6 texte pas encore en vigueur", ("pas_encore_en_vigueur", "?R"),
                  [("texte", "?R", ANY, ANY, "?Dt", ANY, ANY), ("date_ref", "?D"), (">", "?Dt", "?D")],
                  "{R} ne prend effet que le {Dt} : il n'existe pas encore au {D}", 0,
                  "Un texte n'est applicable qu'à partir de sa date d'effet (publication, sauf disposition contraire)."))
    R.append(Rule("R7 circulaire", ("valeur_indicative", "?R"),
                  [("texte", "?R", ANY, ANY, ANY, ANY, 1)],
                  "{R} est une circulaire : interprétation de l'administration, qui ne s'impose pas au juge", 0,
                  "Rang 5 de la hiérarchie des normes."))
    for rel in ("modifie", "complete", "abroge"):
        R.append(Rule(f"R8 lien ({rel})", ("lie", "?T", "?R"), [(rel, "?T", "?R", ANY)], "{T} {rel} un article de {R}".replace("{rel}", rel), 0))
    # ================= strate 1 =================
    R.append(Rule("R9 article pas encore créé", ("inexistant", "?R", "?N", "?D"),
                  [("article", "?R", "?N"), ("date_ref", "?D"), Not(("existe", "?R", "?N"))],
                  "{R} art. {N} n'existait pas au {D}", 1,
                  "Un article créé par un texte modificatif (12 bis, 87 bis…) n'existe pas avant ce texte."))
    R.append(Rule("R10 règle actuelle d'un article abrogé", ("regle_actuelle", "?R", "?N", "?R2", "?N2", "renvoi"),
                  [("abrogue", "?R", "?N", ANY, ANY), ("repris_dans", "?R", "?N", "?R2", "?N2")],
                  "la règle de {R} art. {N} (abrogé) se lit maintenant dans {R2} art. {N2}", 1,
                  "Renvois de data/amendements.yaml : l'article abrogé n'est pas supprimé, il est remplacé."))
    R.append(Rule("R11 divergence FR/AR", ("divergence_fr_ar", "?R", "?N", "?S1", "?S2"),
                  [("applicable", "?V1", "?R", "?N", "fr"), ("applicable", "?V2", "?R", "?N", "ar"),
                   ("nombres", "?V1", "?S1"), ("nombres", "?V2", "?S2"), ("incompatibles", "?S1", "?S2")],
                  "les éditions FR ({S1}) et AR ({S2}) de {R} art. {N} donnent des nombres différents : afficher les deux textes et l'écart, confiance réduite ; aucun texte réglant ce désaccord n'a été trouvé (absence de preuve) ; à vérifier sur le PDF", 1,
                  "Afficher les deux et signaler (docs/ontologie.md, règle 6) ; l'arabe (édition originale) sert de référence d'AFFICHAGE, jamais de règle de décision cachée (docs/edition_reference.md, réponse de l'enseignant du 05/12/2026)."))
    R.append(Rule("R17 confiance réduite", ("confiance_reduite", "?R", "?N", "divergence FR/AR"),
                  [("divergence_fr_ar", "?R", "?N", ANY, ANY)],
                  "{R} art. {N} : confiance réduite (divergence FR/AR non tranchée par un texte)", 2,
                  "Semaine 5 : une divergence entre éditions n'est jamais résolue en silence ; elle baisse le niveau de confiance affiché (explain.py)."))
    R.append(Rule("R12 article du même numéro de base", ("a_joindre", "?R", "?N2", "?N"),
                  [("candidat", "?R", "?N"), ("article", "?R", "?N2"), ("applicable", ANY, "?R", "?N2", ANY), ("meme_famille", "?N", "?N2")],
                  "{R} art. {N2} (même numéro de base que l'article {N}) est joint au dossier", 1,
                  "12 bis, 73-1…73-6 complètent l'article 12 ou 73 : la question sur l'un touche aussi les autres."))
    R.append(Rule("R16 règle de l'époque", ("regle_de_l_epoque", "?R", "?N", "?R2", "?N2"),
                  [("candidat", "?R2", "?N2"), ("pas_encore_en_vigueur", "?R2"), ("repris_dans", "?R", "?N", "?R2", "?N2"), ("date_ref", "?D")],
                  "{R2} art. {N2} n'est pas encore en vigueur au {D} : la règle de l'époque se lit dans {R} art. {N}", 1,
                  "Inverse de R10 : la recherche renvoie le texte récent, mais la question porte sur une date où l'ancien article s'appliquait."))
    # ================= strate 2 : conclusions qui nient une conclusion précédente =================
    R.append(Rule("R13 abrogé sans reprise connue", ("consulter_texte", "?T", "?R", "?N"),
                  [("abrogue", "?R", "?N", "?T", ANY), Not(("regle_actuelle", "?R", "?N", ANY, ANY, ANY))],
                  "{R} art. {N} est abrogé par {T} et aucune reprise n'est référencée : lire {T}", 2))
    common = [("candidat", "?R1", "?N1"), ("candidat", "?R2", "?N2"), ("theme", "?R1", "?N1", "?C"), ("theme", "?R2", "?N2", "?C"),
              ("texte", "?R1", ANY, ANY, "?Dt1", "?G1", ANY), ("texte", "?R2", ANY, ANY, "?Dt2", "?G2", ANY)]
    guards = [Not(("pas_encore_en_vigueur", "?R1")), Not(("pas_encore_en_vigueur", "?R2")),
              Not(("abrogue", "?R1", "?N1", ANY, ANY)), Not(("abrogue", "?R2", "?N2", ANY, ANY))]
    R.append(Rule("R14 hiérarchie des normes", ("prevaut", "?R1", "?N1", "?R2", "?N2", "hiérarchie"),
                  common + [("<", "?G1", "?G2")] + guards,
                  "{R1} art. {N1} (rang {G1}) l'emporte sur {R2} art. {N2} (rang {G2}) en cas de contradiction sur « {C} »", 2,
                  "Le rang le plus petit (norme supérieure) l'emporte : docs/ontologie.md, règle 5."))
    R.append(Rule("R15 postériorité", ("prevaut", "?R1", "?N1", "?R2", "?N2", "postériorité"),
                  common + [("theme", "?R1", "?N1", "?C2"), ("theme", "?R2", "?N2", "?C2"), ("!=", "?C", "?C2"),
                            ("==", "?G1", "?G2"), (">", "?Dt1", "?Dt2"), Not(("lie", "?R1", "?R2")), Not(("lie", "?R2", "?R1"))] + guards,
                  "à rang égal ({G1}), {R1} art. {N1} (du {Dt1}) l'emporte sur {R2} art. {N2} (du {Dt2}) en cas de contradiction sur « {C} »", 2,
                  "À rang égal, le texte le plus récent l'emporte ; seulement si les deux articles partagent au moins deux thèmes (un seul thème = trop de faux rapprochements : « salaire » apparaît partout) et pas entre un texte et son texte modificatif (versions)."))
    return R


def build_engine() -> Engine:
    return Engine(build_rules(), builtins=BUILTINS, param_preds=PARAM_PREDICATES)
