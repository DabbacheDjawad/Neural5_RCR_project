"""Moteur de règles à chaînage avant (semaine 4, cours « Raisonnement par règles »).

Vocabulaire du cours -> code
  fait        un tuple : ("version", 709, "loi:90-11", "12", "fr", "1990-04-21", "1996-07-10", "remplacee")
  prédicat    le premier élément du tuple ; arité = nombre d'arguments
  règle       Rule(nom, tête, corps) : SI corps ALORS tête (clause de Horn, une seule conclusion)
  variable    une chaîne qui commence par « ? » (« ?R », « ?N ») ; « ?_ » = variable anonyme
  unification mise en correspondance d'un motif (avec variables) et d'un fait (sans variable)
  chaînage avant : appliquer les règles à tous les faits jusqu'à saturation (plus rien de nouveau)
  fait dérivé    conclu par une règle ; fait de base = donné au départ
  paramètre      fait de base qui change d'une question à l'autre (ex. date_ref)
  trace de preuve KB.explain(fait) : quelles règles et quels faits ont conduit à la conclusion
  « et si ? »    KB.what_if(add=..., remove=...) : on change UNE donnée et on compare les conclusions

Conditions possibles dans le corps d'une règle
  atome       ("version", "?V", "?R", ...)                 doit unifier avec un fait connu
  test        ("<=", "?De", "?D"), ("!=", "?a", "?b")      comparaison (dates ISO : l'ordre alphabétique suffit)
  prédicat externe  fourni à Engine(builtins={"meme_famille": fonction})
  négation    Not(("existe", "?R", "?N"))                  négation par l'échec : aucun fait ne correspond
Les tests et les négations doivent porter sur des variables déjà liées par un atome.
Négation et stratification : une règle de strate s ne peut nier que des prédicats produits par des
règles de strate < s (vérifié à la construction).
"""
from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator

Fact = tuple

COMPARATORS: dict[str, Callable[[Any, Any], bool]] = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge,
    "==": operator.eq, "!=": operator.ne,
}


def is_var(x: Any) -> bool:
    return isinstance(x, str) and x.startswith("?")


def var_name(x: str) -> str:
    return x[1:]


@dataclass(frozen=True)
class Not:
    """Négation par l'échec : vraie si AUCUN fait ne correspond à l'atome (variables non liées = « quel que soit »)."""
    atom: tuple


@dataclass
class Rule:
    name: str                      # « R3 abrogation »
    head: tuple                    # conclusion (un atome)
    body: list                     # atomes, tests, Not(...)
    template: str = ""             # phrase d'explication ; {R} = valeur de ?R
    stratum: int = 0
    doc: str = ""                  # source juridique ou principe (pour docs/regles.md)


@dataclass
class Derivation:
    rule: str
    premises: tuple            # faits utilisés (atomes du corps)
    checks: tuple              # textes décrivant les tests / négations vérifiés
    text: str                  # phrase d'explication (template rempli)


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def _fmt_fact(f: Fact) -> str:
    return f"{f[0]}({', '.join(str(x) for x in f[1:])})"


def unify(pattern: tuple, fact: Fact, binding: dict | None = None) -> dict | None:
    """Unifie un motif (variables « ?x ») avec un fait sans variable. Retourne le binding enrichi ou None.

    Les faits d'une base sont toujours « clos » (sans variable) : c'est le cas particulier de l'unification
    où seul un côté contient des variables, on parle aussi de « filtrage » (pattern matching).
    """
    if len(pattern) != len(fact):
        return None
    b = dict(binding or {})
    for p, f in zip(pattern, fact):
        if is_var(p):
            if p == "?_":
                continue
            if p in b:
                if b[p] != f:
                    return None
            else:
                b[p] = f
        elif p != f:
            return None
    return b


def substitute(pattern: tuple, binding: dict) -> Fact:
    return tuple(binding[p] if is_var(p) and p != "?_" else p for p in pattern)


class FactStore:
    """Faits indexés par prédicat et par (prédicat, position, valeur) pour accélérer les jointures."""

    def __init__(self, facts: Iterable[Fact] = ()):
        self.all: set[Fact] = set()
        self.by_pred: dict[str, list[Fact]] = {}
        self._idx: dict[tuple, dict[Any, list[Fact]]] = {}
        for f in facts:
            self.add(f)

    def add(self, fact: Fact) -> bool:
        if fact in self.all:
            return False
        self.all.add(fact)
        self.by_pred.setdefault(fact[0], []).append(fact)
        for (pred, pos), index in self._idx.items():
            if pred == fact[0] and pos < len(fact):
                index.setdefault(fact[pos], []).append(fact)
        return True

    def candidates(self, pattern: tuple, binding: dict) -> list[Fact]:
        pred = pattern[0]
        for pos in range(1, len(pattern)):
            p = pattern[pos]
            if is_var(p):
                if p == "?_" or p not in binding:
                    continue
                value = binding[p]
            else:
                value = p
            key = (pred, pos)
            if key not in self._idx:
                index: dict[Any, list[Fact]] = {}
                for f in self.by_pred.get(pred, []):
                    if pos < len(f):
                        index.setdefault(f[pos], []).append(f)
                self._idx[key] = index
            return self._idx[key].get(value, [])
        return self.by_pred.get(pred, [])


class KB:
    """Résultat d'un calcul : faits de base + faits dérivés + preuves."""

    def __init__(self, engine: "Engine", base: set[Fact], store: FactStore, deriv: dict[Fact, Derivation], rounds: int):
        self.engine, self.base, self.store, self.deriv, self.rounds = engine, base, store, deriv, rounds

    @property
    def facts(self) -> set[Fact]:
        return self.store.all

    @property
    def derived(self) -> set[Fact]:
        return set(self.deriv)

    def facts_of(self, pred: str) -> list[Fact]:
        return list(self.store.by_pred.get(pred, []))

    def holds(self, fact: Fact) -> bool:
        return fact in self.store.all

    def query(self, pattern: tuple) -> list[dict]:
        """But : toutes les façons d'unifier le motif avec les faits connus (ex. ("abrogue", "?R", "22", "?T", "?A"))."""
        out = []
        for f in self.store.candidates(pattern, {}):
            b = unify(pattern, f)
            if b is not None:
                out.append(b)
        return out

    def explain(self, fact: Fact, _depth: int = 0, _seen: set | None = None) -> list[str]:
        """Trace de preuve : lignes de texte indentées (conclusion, règle, faits utilisés)."""
        seen = _seen if _seen is not None else set()
        pad = "   " * _depth
        if fact in self.deriv:
            d = self.deriv[fact]
            lines = [f"{pad}{_fmt_fact(fact)}", f"{pad}└─ {d.rule} : {d.text}" if d.text else f"{pad}└─ {d.rule}"]
            if fact in seen:
                return lines[:1] + [f"{pad}   (déjà expliqué plus haut)"]
            seen.add(fact)
            for p in d.premises:
                lines += self.explain(p, _depth + 1, seen)
            for c in d.checks:
                lines.append(f"{pad}   · {c}")
            return lines
        tag = "paramètre" if fact[0] in self.engine.param_preds else "fait"
        return [f"{pad}{_fmt_fact(fact)}   [{tag}]"]

    def what_if(self, add: Iterable[Fact] = (), remove: Iterable[Fact] = ()) -> "WhatIf":
        """« Et si… ? » : on change des faits de base, on recalcule, on compare les faits dérivés."""
        new_base = (set(self.base) - set(remove)) | set(add)
        after = self.engine.run(new_base)
        return WhatIf(before=self, after=after, gained=after.derived - self.derived, lost=self.derived - after.derived)


@dataclass
class WhatIf:
    before: KB
    after: KB
    gained: set
    lost: set


class Engine:
    def __init__(self, rules: list[Rule], builtins: dict[str, Callable[..., bool]] | None = None,
                 param_preds: Iterable[str] = ()):
        self.rules = list(rules)
        self.builtins = dict(builtins or {})
        self.param_preds = set(param_preds)
        self._validate()
        self.strata = sorted({r.stratum for r in self.rules})

    # ---- classification des conditions
    def _is_test(self, c) -> bool:
        return isinstance(c, tuple) and len(c) >= 1 and (c[0] in COMPARATORS or c[0] in self.builtins)

    def _split(self, rule: Rule) -> tuple[list[tuple], list]:
        atoms = [c for c in rule.body if isinstance(c, tuple) and not self._is_test(c)]
        tests = [c for c in rule.body if isinstance(c, Not) or self._is_test(c)]
        return atoms, tests

    def _validate(self) -> None:
        heads_by_pred: dict[str, set[int]] = {}
        for r in self.rules:
            heads_by_pred.setdefault(r.head[0], set()).add(r.stratum)
        for r in self.rules:
            atoms, tests = self._split(r)
            bound = {t for a in atoms for t in a[1:] if is_var(t) and t != "?_"}
            for h in r.head[1:]:
                if is_var(h) and h not in bound:
                    raise ValueError(f"{r.name} : la variable {h} de la tête n'est liée par aucun atome du corps")
            for t in tests:
                args = t.atom[1:] if isinstance(t, Not) else t[1:]
                for x in args:
                    if is_var(x) and x != "?_" and x not in bound and not isinstance(t, Not):
                        raise ValueError(f"{r.name} : test {t} sur la variable {x} non liée")
                if isinstance(t, Not):
                    pred = t.atom[0]
                    for s in heads_by_pred.get(pred, ()):
                        if s >= r.stratum:
                            raise ValueError(
                                f"{r.name} (strate {r.stratum}) nie « {pred} » produit à la strate {s} : "
                                "la négation doit porter sur une strate inférieure")

    # ---- évaluation d'un corps de règle
    def _solve(self, atoms: list[tuple], tests: list, i: int, binding: dict, premises: tuple,
               store: FactStore) -> Iterator[tuple[dict, tuple]]:
        if i == len(atoms):
            yield binding, premises
            return
        pattern = atoms[i]
        for fact in list(store.candidates(pattern, binding)):
            b = unify(pattern, fact, binding)
            if b is not None:
                yield from self._solve(atoms, tests, i + 1, b, premises + (fact,), store)

    def _check_tests(self, tests: list, binding: dict, store: FactStore) -> tuple[bool, list[str]]:
        notes: list[str] = []
        for t in tests:
            if isinstance(t, Not):
                pat = t.atom
                if any(unify(pat, f, binding) is not None for f in store.candidates(pat, binding)):
                    return False, []
                notes.append("aucun fait " + _fmt_pattern(pat, binding))
                continue
            args = [binding[x] if is_var(x) else x for x in t[1:]]
            fn = COMPARATORS.get(t[0]) or self.builtins[t[0]]
            if not fn(*args):
                return False, []
            notes.append(f"{t[0]}({', '.join(str(a) for a in args)})" if t[0] not in COMPARATORS
                         else f"{args[0]} {t[0]} {args[1]}")
        return True, notes

    def run(self, facts: Iterable[Fact], max_rounds: int = 100) -> KB:
        base = set(facts)
        store = FactStore(base)
        deriv: dict[Fact, Derivation] = {}
        rounds = 0
        for stratum in self.strata:
            rules = [r for r in self.rules if r.stratum == stratum]
            changed = True
            while changed:
                changed = False
                rounds += 1
                if rounds > max_rounds:
                    raise RuntimeError("chaînage avant : trop de tours (règles qui bouclent ?)")
                for r in rules:
                    atoms, tests = self._split(r)
                    for binding, premises in self._solve(atoms, tests, 0, {}, (), store):
                        ok, notes = self._check_tests(tests, binding, store)
                        if not ok:
                            continue
                        head = substitute(r.head, binding)
                        if head in store.all:
                            continue
                        text = r.template.format_map(_SafeDict({var_name(k): v for k, v in binding.items()})) if r.template else ""
                        store.add(head)
                        deriv[head] = Derivation(r.name, premises, tuple(notes), text)
                        changed = True
        return KB(self, base, store, deriv, rounds)


def _fmt_pattern(pattern: tuple, binding: dict) -> str:
    shown = tuple(binding.get(x, "…") if is_var(x) else x for x in pattern)
    return _fmt_fact(shown)
