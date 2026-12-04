"""Semaine 4 : raisonnement. Règles explicites (moteur à chaînage avant) combinées au LLM (RAG).

engine.py   moteur de règles : faits, règles à variables, unification, chaînage avant, trace de preuve, « et si ? »
refs.py     références et conventions partagées (citations, refus, éléments de contexte)
facts.py    base SQLite -> base de faits
rules.py    les règles juridiques (R1..R16) et le vocabulaire (prédicats)
legal.py    dossier juridique d'une question : versions en vigueur, abrogations, divergences, priorités
retrieve.py recherche hybride BM25 + embeddings E5, expansion des abréviations
prompts.py  consigne v1 (vague) et v2 (règles explicites)
gate.py     garde-fous avant le LLM : périmètre, seuil de refus
verify.py   contrôles après le LLM : citations, nombres, articles abrogés, phrases (optionnel)
rag.py      enchaînement complet : question -> réponse citée, vérifiée, avec trace
"""
