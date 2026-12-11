"""Semaine 4 - Poser une question à Jurideazor : recherche + règles + modèle + vérification, avec la trace des règles.

Exemples
  python scripts/ask.py "Quelle est la durée légale hebdomadaire du travail ?"
  python scripts/ask.py "Quelle était la durée légale du travail en 1995 ?" --trace
  python scripts/ask.py "Que dit l'article 12 ?" --date 1993-01-01
  python scripts/ask.py "..." --mode v1            # RAG simple (point de comparaison)
  python scripts/ask.py "..." --no-dense           # sans le modèle E5 (BM25 seul)
  python scripts/ask.py "..." --dry-run            # recherche + règles + consigne, SANS appeler le modèle
  python scripts/ask.py "J'ai travaillé 6 mois : combien de jours de congé ?" --tools plan --explain
  python scripts/ask.py "..." --tools native       # le modèle choisit l'outil (function calling, +1 appel)
  python scripts/ask.py "..." --json               # réponse + explication + sources en JSON (pour l'interface et l'évaluation)

Chaque appel au modèle consomme le quota Groq (30 requêtes/min, 200 000 jetons/jour) ; les réponses sont mises en cache.
"""
import argparse
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")          # macOS : évite le conflit torch / OpenMP

from jurideazor.config import load_config
from jurideazor.reasoning.explain import explain, render_text
from jurideazor.reasoning.rag import MODES, TOOLS_MODES, build_pipeline, format_answer


class _NoLLM:
    stats = {"api_calls": 0}
    last = None

    def generate(self, prompt, system="", use_cache=True):
        self.last = (system, prompt)
        return "(dry-run : le modèle n'est pas appelé)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question")
    ap.add_argument("--mode", choices=MODES, default="regles")
    ap.add_argument("--date", help="date de référence AAAA-MM-JJ (sinon : détectée dans la question, sinon aujourd'hui)")
    ap.add_argument("--trace", action="store_true", help="affiche la trace des règles et les preuves")
    ap.add_argument("--judge", action="store_true", help="contrôle V4 : un 2e appel vérifie chaque phrase")
    ap.add_argument("--no-dense", action="store_true", help="BM25 seul (n'a pas besoin de sentence-transformers)")
    ap.add_argument("--tools", choices=TOOLS_MODES, default="off", help="outils de calcul (semaine 5) : plan = détection d'intention, native = le modèle choisit")
    ap.add_argument("--explain", action="store_true", help="affiche le parcours, le niveau de confiance motivé et la trajectoire (semaine 5)")
    ap.add_argument("--json", action="store_true", help="sortie JSON : réponse, sources citées, explication")
    ap.add_argument("--dry-run", action="store_true", help="n'appelle pas le modèle ; affiche la consigne qui serait envoyée")
    args = ap.parse_args()

    cfg = load_config()
    llm = _NoLLM() if args.dry_run else None
    pipe = build_pipeline(cfg, args.mode, use_dense=not args.no_dense, judge=args.judge, llm=llm, tools=args.tools)
    ans = pipe.answer(args.question, date_ref=args.date)
    if args.dry_run:
        if ans.refused:
            print(f"Refus avant le modèle : {ans.refusal_rule} — {ans.refusal_reason}")
        elif llm.last:
            print("=== CONSIGNE ===\n" + llm.last[0] + "\n\n=== MESSAGE ===\n" + llm.last[1])
        print("--- passages retenus :", [(i.ref, i.no, i.etat, i.origin) for i in ans.items])
        print("--- trace :"); [print("  ", t) for t in ans.trace]
        return
    if args.json:
        import json
        from jurideazor.web.payload import answer_payload
        print(json.dumps(answer_payload(ans, pipe), ensure_ascii=False, indent=2))
        return
    print(format_answer(ans, trace=args.trace))
    if args.explain:
        print("\n" + "=" * 70 + "\nEXPLICATION\n" + "=" * 70)
        print(render_text(explain(ans), with_proofs=args.trace))


if __name__ == "__main__":
    main()
