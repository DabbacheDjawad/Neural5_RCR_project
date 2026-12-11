"""Semaine 5 - Interface web de Jurideazor : question -> réponse + sources cliquables + raisonnement + confiance.

  python scripts/serve.py                 # http://127.0.0.1:5000  (modèle Groq, clé GROQ_API_KEY dans .env)
  python scripts/serve.py --stub          # DÉMONSTRATION sans appeler le modèle (la « réponse » est un extrait du premier article)
  python scripts/serve.py --no-dense      # sans le modèle E5 (BM25 seul)

Une seule page, aucune ressource externe (fonctionne hors ligne). Toute donnée dynamique est insérée avec textContent
(pas d'innerHTML sur du texte venant du modèle) ; seul le texte de la réponse est transformé côté serveur, après échappement.
Le quota gratuit du modèle est protégé : une requête à la fois et au plus MAX_PER_MIN questions par minute.
"""
from __future__ import annotations

import re
import sqlite3
import threading
import time
from collections import deque
from typing import Any

from flask import Flask, jsonify, request

from jurideazor.reasoning.rag import MODES, TOOLS_MODES, RagPipeline
from jurideazor.web.payload import answer_payload

MAX_PER_MIN = 10
EXAMPLES = [
    "Quelle était la durée légale hebdomadaire du travail en 1995 ?",
    "Quelle est la durée légale hebdomadaire du travail aujourd'hui ?",
    "Un contrat de travail peut-il être conclu à l'oral ?",
    "Quelle est la durée maximale de la période d'essai ?",
    "J'ai travaillé 6 mois cette année : combien de jours de congé ai-je acquis ?",
    "Quelle est la durée du préavis en France ?",
]


class StubLLM:
    """Démonstration : « répond » en reprenant la première phrase du premier article fourni, avec sa citation. N'appelle aucun service."""
    stats = {"api_calls": 0}

    def generate(self, prompt: str, system: str = "", use_cache: bool = True) -> str:
        m = re.search(r"\[([^\]|]+?)(?: \| [^\]]*)?\]\n(.+)", prompt)
        if not m:
            return "Je ne trouve pas de règle dans le corpus."
        body = re.sub(r"^\s*Art\.?\s*\S+\s*[.:—–-]+\s*", "", re.sub(r"\s+", " ", m.group(2)))      # retire « Art. 33. — »
        first = re.split(r"(?<=[.;])\s", body)[0][:300]
        return f"(Mode démonstration, le modèle n'est pas appelé.) {first} [{m.group(1)}]"


class Factory:
    """Charge une seule fois le moteur de recherche, la base et le modèle ; fabrique un pipeline par (mode, outils)."""

    def __init__(self, cfg: dict, use_dense: bool = True, stub: bool = False):
        from jurideazor.llm.client import LLMClient
        from jurideazor.reasoning.legal import LegalKB
        from jurideazor.reasoning.retrieve import Retriever
        self.rag = cfg.get("rag", {}) or {}
        self.retriever = Retriever.from_cfg(cfg, model_name=self.rag.get("model", "intfloat/multilingual-e5-small"), use_dense=use_dense)
        self.legal = LegalKB.from_cfg(cfg)
        self.llm = StubLLM() if stub else LLMClient(cfg)
        self.conn = sqlite3.connect(cfg["paths"]["db"], check_same_thread=False)
        self._pipes: dict[tuple[str, str], RagPipeline] = {}

    def pipeline(self, mode: str, tools: str) -> RagPipeline:
        key = (mode, tools if mode == "regles" else "off")
        if key not in self._pipes:
            r = self.rag
            self._pipes[key] = RagPipeline(self.retriever, self.llm, self.legal if mode == "regles" else None, mode, k=r.get("k", 5),
                                           seuil_dense=r.get("seuil_dense", 0.78), seuil_couverture=r.get("seuil_couverture", 0.40),
                                           max_chars=r.get("max_chars", 900), max_tokens=r.get("max_tokens", 3500), tools=key[1])
        return self._pipes[key]


def create_app(factory: Any) -> Flask:
    app = Flask(__name__)
    lock, recent = threading.Lock(), deque()

    @app.get("/")
    def index():
        return PAGE.replace("__EXAMPLES__", jsonify(EXAMPLES).get_data(as_text=True))

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "dense": not getattr(factory.retriever, "dense_error", None), "stub": isinstance(factory.llm, StubLLM),
                        "model_calls": getattr(factory.llm, "stats", {}).get("api_calls", 0)})

    @app.post("/api/ask")
    def ask():
        body = request.get_json(silent=True) or {}
        q = str(body.get("question", "")).strip()
        mode, tools = body.get("mode", "regles"), body.get("tools", "plan")
        date = str(body.get("date", "")).strip() or None
        if not 3 <= len(q) <= 600:
            return jsonify({"error": "La question doit faire entre 3 et 600 caractères."}), 400
        if mode not in MODES or tools not in TOOLS_MODES:
            return jsonify({"error": "mode ou outils inconnus"}), 400
        if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return jsonify({"error": "date au format AAAA-MM-JJ"}), 400
        now = time.time()
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= MAX_PER_MIN:
            return jsonify({"error": f"Trop de questions ({MAX_PER_MIN} par minute) : le quota du modèle est partagé. Réessayez dans un instant."}), 429
        recent.append(now)
        with lock:
            try:
                pipe = factory.pipeline(mode, tools)
                a = pipe.answer(q, date_ref=date)
                return jsonify(answer_payload(a, pipe, factory.conn))
            except Exception as e:                                # clé absente, quota, réseau : message clair, pas de trace
                return jsonify({"error": f"{type(e).__name__} : {e}"}), 502

    return app


PAGE = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jurideazor - droit du travail algérien</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2430;--mut:#5b6675;--line:#dde2e9;--acc:#0b5cab;--ok:#1a7f4b;--warn:#b26a00;--bad:#b3261e;--info:#4a5a73}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:#0f2744;color:#fff;padding:14px 22px}header h1{margin:0;font-size:19px}header p{margin:2px 0 0;color:#b9c7dc;font-size:13px}
main{max-width:1100px;margin:0 auto;padding:18px;display:grid;gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
h2{font-size:15px;margin:0 0 10px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
textarea{width:100%;min-height:70px;padding:10px;border:1px solid var(--line);border-radius:8px;font:inherit;resize:vertical}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:end;margin-top:10px}label{font-size:12px;color:var(--mut);display:block}
select,input[type=date]{padding:7px;border:1px solid var(--line);border-radius:8px;font:inherit}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 18px;font:inherit;font-weight:600;cursor:pointer}button:disabled{opacity:.5}
.ex{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}.ex button{background:#eef3fa;color:var(--acc);font-weight:400;padding:4px 10px;font-size:13px}
.badge{display:inline-block;padding:2px 10px;border-radius:99px;font-size:12px;font-weight:700;color:#fff}
.b-élevée{background:var(--ok)}.b-moyenne{background:var(--warn)}.b-faible{background:var(--bad)}.b-refus{background:var(--info)}
.answer{font-size:16.5px;line-height:1.7;background:#f8fafc;border-left:4px solid var(--acc);padding:14px 16px;border-radius:8px}
.answer[dir=rtl]{border-left:0;border-right:4px solid var(--acc);font-size:17.5px}
.cite{background:#e0f2fe;padding:1px 6px;border-radius:5px}
header{background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 100%);padding:18px 24px;box-shadow:0 2px 10px rgba(0,0,0,.15)}
.card{border-radius:12px;box-shadow:0 4px 14px rgba(15,23,42,.06)}
.btn-cpy{float:right;background:#f1f5f9;color:#1c2430;border:1px solid #dde2e9;padding:4px 10px;font-size:12px;border-radius:6px}
.btn-cpy:hover{background:#e2e8f0}.cite{color:var(--acc);font-weight:600;text-decoration:none;border-bottom:1px dotted var(--acc)}.cite.bad{color:var(--bad);border-bottom:1px solid var(--bad)}
ul.reasons{margin:8px 0 0;padding-left:20px;color:var(--mut);font-size:13px}.err{color:var(--bad);font-weight:600}
.src{border:1px solid var(--line);border-radius:8px;padding:12px;margin-top:10px;scroll-margin-top:12px}.src:target{border-color:var(--acc);box-shadow:0 0 0 2px #cfe2f7}
.src h3{margin:0 0 6px;font-size:15px}.tag{font-size:11px;padding:1px 8px;border-radius:99px;border:1px solid var(--line);color:var(--mut);margin-left:6px}
.tag.cited{border-color:var(--ok);color:var(--ok)}.tag.abrogee{border-color:var(--bad);color:var(--bad)}.tag.en_vigueur{border-color:var(--ok);color:var(--ok)}
.eds{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px;margin-top:8px}.ed{background:#fafbfc;border:1px solid var(--line);border-radius:6px;padding:8px;font-size:13.5px;white-space:pre-wrap}
.ed b{display:block;font-size:11px;color:var(--mut);text-transform:uppercase;margin-bottom:3px}.ed[dir=rtl]{font-size:15px}.meta{font-size:12.5px;color:var(--mut);margin-top:6px}
ol.steps{list-style:none;padding:0;margin:0}ol.steps li{padding:7px 0;border-top:1px solid var(--line)}ol.steps li:first-child{border-top:0}
.st{display:inline-block;width:20px;text-align:center;font-weight:700}.st.ok{color:var(--ok)}.st.warn{color:var(--warn)}.st.stop{color:var(--bad)}.st.info{color:var(--info)}
details{margin:4px 0 4px 22px;font-size:13.5px}summary{cursor:pointer;color:var(--acc)}pre{white-space:pre-wrap;margin:6px 0;font-size:12.5px;background:#f3f5f8;padding:8px;border-radius:6px}
.traj{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--mut);word-break:break-word}.disc{font-size:12.5px;color:var(--mut)}.hidden{display:none}
.note{background:#fff8e6;border:1px solid #f0d9a0;border-radius:8px;padding:8px 12px;margin-top:8px;font-size:13.5px}
</style></head><body>
<header><h1>Jurideazor</h1><p>Assistant sur le droit du travail algérien : chaque réponse cite l'article exact, dans sa version en vigueur à la date de la question.</p></header>
<main>
<section class="card"><h2>Votre question</h2>
<textarea id="q" placeholder="Ex. : Quelle était la durée légale hebdomadaire du travail en 1995 ?" maxlength="600"></textarea>
<div class="row">
<div><label for="d">Date de référence (facultatif)</label><input type="date" id="d"></div>
<div><label for="m">Moteur</label><select id="m"><option value="regles">Règles juridiques (recommandé)</option><option value="v2">RAG + garde-fous</option><option value="v1">RAG simple</option></select></div>
<div><label for="t">Outils de calcul</label><select id="t"><option value="plan">Activés (détection)</option><option value="native">Choisis par le modèle</option><option value="off">Désactivés</option></select></div>
<button id="go">Poser la question</button></div>
<div class="ex" id="ex"></div></section>
<section id="out" class="hidden">
<div class="card"><h2>Réponse <span id="conf" class="badge"></span><button type="button" class="btn-cpy" id="cpy">📋 Copier</button></h2><div id="ans" class="answer" dir="auto"></div><ul id="why" class="reasons"></ul><div id="bad" class="note hidden"></div><p id="disc" class="disc"></p></div>
<div class="card"><h2>Sources</h2><div id="srcs"></div></div>
<div class="card hidden" id="confl-c"><h2>Conflits et divergences</h2><div id="confl"></div></div>
<div class="card hidden" id="tools-c"><h2>Outils (calculs du programme)</h2><div id="tools"></div></div>
<div class="card"><h2>Raisonnement</h2><ol class="steps" id="steps"></ol><div id="rules"></div><p class="traj" id="traj"></p></div>
</section><p id="msg" class="err"></p>
</main>
<script>
const $=id=>document.getElementById(id), EX=__EXAMPLES__;
const el=(tag,props={},...kids)=>{const e=document.createElement(tag);for(const[k,v]of Object.entries(props)){if(k==="class")e.className=v;else if(k==="text")e.textContent=v;else e.setAttribute(k,v)}kids.flat().forEach(c=>e.append(c));return e};
EX.forEach(x=>{const b=el("button",{text:x});b.onclick=()=>{$("q").value=x;ask()};$("ex").append(b)});
$("go").onclick=ask;
$("cpy").onclick=()=>{navigator.clipboard.writeText($("ans").innerText);$("cpy").textContent="✓ Copié";setTimeout(()=>$("cpy").textContent="📋 Copier",1500)};
$("q").addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key==="Enter")ask()});
async function ask(){
  const q=$("q").value.trim(); if(q.length<3)return;
  $("go").disabled=true;$("msg").textContent="";$("go").textContent="Recherche en cours…";
  try{
    const r=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question:q,date:$("d").value,mode:$("m").value,tools:$("t").value})});
    const j=await r.json(); if(!r.ok){$("msg").textContent=j.error||"Erreur";return}
    render(j);
  }catch(e){$("msg").textContent="Erreur réseau : "+e}finally{$("go").disabled=false;$("go").textContent="Poser la question"}
}
function render(j){
  $("out").classList.remove("hidden");
  const c=j.confidence; $("conf").textContent="Confiance : "+c.level; $("conf").className="badge b-"+c.level;
  $("ans").innerHTML=j.answer_html; $("ans").setAttribute("dir",/[\u0600-\u06FF]/.test($("ans").textContent)?"rtl":"ltr");                        // échappé et balisé côté serveur (sources.link_citations)
  $("why").replaceChildren(...c.reasons.map(r=>el("li",{text:r})));
  const bad=$("bad"); bad.classList.toggle("hidden",!j.unfounded_citations.length);
  bad.textContent=j.unfounded_citations.length?"Citation(s) non fondée(s), à ne pas croire : "+j.unfounded_citations.join(" ; "):"";
  $("disc").textContent=j.disclaimer+(j.date_note?"  ·  Date : "+j.date_ref+" ("+j.date_note+")":"");
  $("srcs").replaceChildren(...(j.sources.length?j.sources.map(srcCard):[el("p",{text:"Aucune source : le système n'a trouvé aucun article applicable.",class:"meta"})]));
  const cf=j.conflicts; $("confl-c").classList.toggle("hidden",!cf.length);
  $("confl").replaceChildren(...cf.map(x=>el("div",{class:"note"},el("b",{text:(x.resolved?"Résolu : ":"Non résolu : ")+x.detail}),el("br"),
     document.createTextNode((x.winner?"Retenu : "+x.winner+" — ":"")+x.principle))));
  const tl=j.tools; $("tools-c").classList.toggle("hidden",!tl.length);
  $("tools").replaceChildren(...tl.map(t=>el("div",{class:"note"},el("b",{text:t.name+(t.ok?"":" (refus)")}),el("br"),document.createTextNode(t.text),
     el("div",{class:"meta",text:"arguments : "+JSON.stringify(t.args)}))));
  $("steps").replaceChildren(...j.steps.map(stepItem));
  $("rules").replaceChildren(...j.rules.filter(r=>r.preuve&&r.preuve.length).map(r=>el("details",{},el("summary",{text:"Preuve "+r.rule+" "+r.name+" : "+r.text}),el("pre",{text:r.preuve.join("\n")}))));
  $("traj").textContent="Trajectoire : "+j.trajectory.join(" → ")+"  ·  appels au modèle : "+j.stats.llm_calls+" (hors cache : "+j.stats.api_calls+")";
  $("out").scrollIntoView({behavior:"smooth"});
}
function srcCard(s){
  const eds=Object.entries(s.texts).map(([l,t])=>el("div",{class:"ed",dir:l==="ar"?"rtl":"ltr"},el("b",{text:"Édition "+(l==="ar"?"arabe (originale)":"française")}),document.createTextNode(t)));
  const jo=s.jo&&s.jo.url?el("a",{href:s.jo.url_page,target:"_blank",rel:"noopener",text:s.jo.label||"Journal officiel"}):el("span",{text:"provenance non enregistrée"});
  return el("div",{class:"src",id:s.id},
    el("h3",{text:s.label},el("span",{class:"tag "+s.etat,text:({en_vigueur:"en vigueur",abrogee:"abrogé",non_suivi:"version non suivie"})[s.etat]||s.etat}),
      el("span",{class:"tag"+(s.cited?" cited":""),text:s.cited?"citée dans la réponse":"consultée"}),
      ...(s.flags.includes("divergence_fr_ar")?[el("span",{class:"tag abrogee",text:"éditions FR/AR différentes"})]:[])),
    el("div",{class:"eds"},eds),
    el("div",{class:"meta"},document.createTextNode("Version valable du "+(s.version_from||"?")+(s.version_to?" au "+s.version_to:" (toujours en vigueur)")+"  ·  "),jo),
    ...s.notes.map(n=>el("div",{class:"meta",text:"Note : "+n})));
}
function stepItem(s){
  const li=el("li",{},el("span",{class:"st "+s.status,text:({ok:"✓",info:"ℹ",warn:"⚠",stop:"■"})[s.status]||"·"}),el("b",{text:s.phase+" — "}),document.createTextNode(s.title+(s.detail?" ("+s.detail+")":"")));
  s.items.forEach(it=>li.append(el("div",{class:"meta",text:"· "+Object.entries(it).filter(([k,v])=>v!==null&&v!==""&&!Array.isArray(v)&&typeof v!=="object").map(([k,v])=>k+" : "+v).join(" | ")})));
  return li;
}
</script></body></html>
"""
