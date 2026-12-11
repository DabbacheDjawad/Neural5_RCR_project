"""Test rapide de l'interface web en mode stub (sans appel au modele)."""
import json, os, sys
os.environ["OMP_NUM_THREADS"] = "1"

out = []

try:
    from jurideazor.config import load_config
    from jurideazor.web.app import Factory, create_app
    cfg = load_config()
    factory = Factory(cfg, use_dense=False, stub=True)
    app = create_app(factory)
    client = app.test_client()

    # 1. Page principale
    r = client.get("/")
    page = r.get_data(as_text=True)
    out.append(f"[1] Page /  status={r.status_code}  has_title={'Jurideazor' in page}  no_placeholder={'__EXAMPLES__' not in page}")

    # 2. Health
    h = client.get("/api/health").get_json()
    out.append(f"[2] /api/health  ok={h.get('ok')}  stub={h.get('stub')}  dense={h.get('dense')}")

    # 3. Questions de demo
    questions = [
        ("Quelle est la duree legale hebdomadaire du travail ?", "regles", "plan"),
        ("Quelle etait la duree legale du travail en 1995 ?", "regles", "plan"),
        ("Un contrat de travail peut-il etre conclu a l'oral ?", "regles", "off"),
        ("Quelle est la duree maximale de la periode d'essai ?", "regles", "plan"),
        ("J'ai travaille 6 mois : combien de jours de conge ai-je acquis ?", "regles", "plan"),
        ("Quelle est la duree du preavis en France ?", "regles", "off"),  # hors corpus -> refus attendu
    ]
    for q, mode, tools in questions:
        resp = client.post("/api/ask", json={"question": q, "mode": mode, "tools": tools})
        j = resp.get_json()
        if resp.status_code != 200:
            out.append(f"[Q] '{q[:50]}' -> ERROR {resp.status_code}: {j.get('error','?')}")
            continue
        refused = j.get("refused", False)
        conf = j.get("confidence", {}).get("level", "?")
        n_src = len(j.get("sources", []))
        answer_preview = (j.get("answer") or "")[:120].replace("\n", " ")
        out.append(f"[Q] '{q[:50]}'")
        out.append(f"    refused={refused}  confidence={conf}  sources={n_src}")
        out.append(f"    answer: {answer_preview}")
        if j.get("conflicts"):
            out.append(f"    conflicts: {len(j['conflicts'])}")
        if j.get("tools"):
            out.append(f"    tools: {[t['name'] for t in j['tools']]}")
        if j.get("unfounded_citations"):
            out.append(f"    UNFOUNDED: {j['unfounded_citations']}")

    # 4. Bad requests
    bad = client.post("/api/ask", json={"question": "ab"})
    out.append(f"[4] Short question -> {bad.status_code} (expected 400)")
    bad2 = client.post("/api/ask", json={"question": "ok ok ok", "mode": "pirate"})
    out.append(f"[4] Bad mode -> {bad2.status_code} (expected 400)")

except Exception as e:
    import traceback
    out.append(f"EXCEPTION: {e}")
    out.append(traceback.format_exc())

result = "\n".join(out)
# Write to file (UTF-8 safe)
with open("test_web_result.txt", "w", encoding="utf-8") as f:
    f.write(result + "\n")
# Also try stdout
try:
    sys.stdout.buffer.write((result + "\n").encode("utf-8", errors="replace"))
    sys.stdout.buffer.flush()
except Exception:
    pass
