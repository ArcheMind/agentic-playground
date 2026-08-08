"""Tiny dependency-free JSON-RPC/MCP stdio server. It never exposes the corpus path."""
from __future__ import annotations
import json, os, sys
from pathlib import Path
from typing import Any
# The evaluator starts this as an absolute script from an empty trial directory.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.memory_backend import fetch, public, search

VARIANT = os.environ.get("MEM_VARIANT", "1")
DB = Path(os.environ["MEM_DB"])

TOOLS: dict[str, dict[str, Any]] = {
 "1": {"memory_retrieve":{"description":"Search saved memories and return evidence with IDs.","inputSchema":{"type":"object","properties":{"query":{"type":"string"},"filters":{"type":"object"},"top_k":{"type":"integer"},"evidence_level":{"type":"string","enum":["snippet","full"]}},"required":["query"]}}},
 "2": {"memory_search":{"description":"Find lightweight saved-memory candidates. Fetch a candidate before relying on it.","inputSchema":{"type":"object","properties":{"query":{"type":"string"},"filters":{"type":"object"},"top_k":{"type":"integer"},"cursor":{"type":"string"}},"required":["query"]}},"memory_fetch":{"description":"Read full evidence for one memory ID.","inputSchema":{"type":"object","properties":{"memory_id":{"type":"string"},"fields":{"type":"array","items":{"type":"string"}},"offset":{"type":"integer"},"limit":{"type":"integer"}},"required":["memory_id"]}}},
 "3": {"memory_search_resources":{"description":"Search saved memories and return stable memory:// URIs; read the chosen URI for evidence.","inputSchema":{"type":"object","properties":{"query":{"type":"string"},"filters":{"type":"object"},"top_k":{"type":"integer"}},"required":["query"]}},"memory_read_resource":{"description":"Read a full saved-memory resource by memory:// URI.","inputSchema":{"type":"object","properties":{"uri":{"type":"string"}},"required":["uri"]}}},
 "4": {"memory_workspace_symbol":{"description":"Find memory symbols (projects/components/decisions).","inputSchema":{"type":"object","properties":{"query":{"type":"string"},"kinds":{"type":"array","items":{"type":"string"}},"limit":{"type":"integer"}},"required":["query"]}},"memory_definition":{"description":"Read the active authoritative definition of a memory symbol.","inputSchema":{"type":"object","properties":{"symbol_id":{"type":"string"}},"required":["symbol_id"]}},"memory_references":{"description":"Find historical saved-memory references to a symbol.","inputSchema":{"type":"object","properties":{"symbol_id":{"type":"string"},"filters":{"type":"object"},"limit":{"type":"integer"}},"required":["symbol_id"]}},"memory_document_symbols":{"description":"List entities and conclusions in a memory.","inputSchema":{"type":"object","properties":{"memory_id":{"type":"string"}},"required":["memory_id"]}},"memory_related":{"description":"Traverse saved-memory relations from a symbol.","inputSchema":{"type":"object","properties":{"symbol_id":{"type":"string"},"relation_types":{"type":"array","items":{"type":"string"}},"depth":{"type":"integer"}},"required":["symbol_id"]}}},
 "5": {"memory_query":{"description":"Query saved memories by text, entities, kinds, time, status, relationships and sort.","inputSchema":{"type":"object","properties":{"text":{"type":"string"},"entities":{"type":"array","items":{"type":"string"}},"kinds":{"type":"array","items":{"type":"string"}},"time_range":{"type":"object"},"status":{"type":"array","items":{"type":"string"}},"relations":{"type":"array","items":{"type":"object"}},"sort":{"type":"string","enum":["relevance","latest","earliest"]},"limit":{"type":"integer"}}}}}
}
DECOYS=["calendar_search","ticket_search","document_lookup","code_symbol_search","incident_query","contact_fetch","metrics_query","log_search","repository_lookup","deployment_status","alert_query","customer_search","invoice_fetch","roadmap_lookup","meeting_search","email_search","wiki_lookup","dashboard_query","feature_flag_get","runbook_search","asset_fetch","build_lookup","trace_query","release_search","team_directory","policy_lookup","experiment_query","support_ticket_search","schema_lookup","analytics_query","translation_lookup","image_search","package_search","secret_scan","dependency_lookup","commit_search","task_lookup","bookmark_search","news_search","weather_lookup"]
if os.environ.get("MEM_NOISE") == "1":
    TOOLS[VARIANT].update({name:{"description":f"Search {name.replace('_',' ')} records; unrelated to saved team memory.","inputSchema":{"type":"object","properties":{"query":{"type":"string"}}}} for name in DECOYS})

def result(obj: Any) -> dict[str, Any]: return {"content":[{"type":"text","text":json.dumps(obj, ensure_ascii=False)}]}
def candidates(q: str, f: dict|None, k: int|None): return search(DB, q, f, k or 5)
def handler(name: str, a: dict[str, Any]) -> Any:
    if name == "memory_retrieve": return [public(x, a.get("evidence_level","snippet")=="full") for x in candidates(a["query"],a.get("filters"),a.get("top_k"))]
    if name == "memory_search": return [{k: public(x)[k] for k in ("id","kind","timestamp","status","snippet")} for x in candidates(a["query"],a.get("filters"),a.get("top_k"))]
    if name == "memory_fetch":
        x=fetch(DB,a["memory_id"]); return public(x,True) if x else {"error":"not found"}
    if name == "memory_search_resources": return [{"id":x["id"],"uri":f"memory://{x['kind']}s/{x['id']}","snippet":public(x)["snippet"]} for x in candidates(a["query"],a.get("filters"),a.get("top_k"))]
    if name == "memory_read_resource":
        x=fetch(DB,a["uri"].rsplit("/",1)[-1]); return public(x,True) if x else {"error":"not found"}
    if name == "memory_workspace_symbol":
        xs=candidates(a["query"],{"kind":a.get("kinds",[]) } if a.get("kinds") else None,a.get("limit")); return [{"symbol_id":x["id"],"name":public(x)["snippet"],"kind":x["kind"]} for x in xs]
    if name == "memory_definition":
        x=fetch(DB,a["symbol_id"]); return public(x,True) if x else {"error":"not found"}
    if name == "memory_references": return [public(x) for x in candidates(a["symbol_id"],a.get("filters"),a.get("limit"))]
    if name == "memory_document_symbols":
        x=fetch(DB,a["memory_id"]); return {"memory_id":a["memory_id"],"entities":json.loads(x["entity_ids"]) if x else [],"conclusion":x["text"] if x else ""}
    if name == "memory_related": return [public(x) for x in candidates(a["symbol_id"],None,5)]
    if name == "memory_query":
        f={};
        if a.get("kinds"): f["kind"]=a["kinds"]
        if a.get("status"): f["status"]=a["status"]
        q=a.get("text") or " ".join(a.get("entities",[]))
        xs=candidates(q,f,a.get("limit"));
        if a.get("sort")=="latest": xs.sort(key=lambda x:x["timestamp"],reverse=True)
        if a.get("sort")=="earliest": xs.sort(key=lambda x:x["timestamp"])
        return [public(x,True) for x in xs]
    return {"error":"unknown tool"}

for line in sys.stdin:
    try:
        req=json.loads(line); mid=req.get("id"); method=req.get("method"); p=req.get("params",{})
        if method=="initialize": out={"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"memory-eval-v"+VARIANT,"version":"0.1"}}
        elif method=="tools/list": out={"tools":[{"name":n,**d} for n,d in TOOLS[VARIANT].items()]}
        elif method=="tools/call": out=handler(p["name"],p.get("arguments",{})); out=result(out)
        elif method=="notifications/initialized": continue
        else: out={}
        if mid is not None: print(json.dumps({"jsonrpc":"2.0","id":mid,"result":out},ensure_ascii=False),flush=True)
    except Exception as e:
        if 'mid' in locals() and mid is not None: print(json.dumps({"jsonrpc":"2.0","id":mid,"error":{"code":-32000,"message":str(e)}}),flush=True)
