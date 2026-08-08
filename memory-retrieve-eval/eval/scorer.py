from __future__ import annotations
import re
from typing import Any
from .event_parser import event_texts, final_answer

MEM_TOOLS={"1":["memory_retrieve"],"2":["memory_search","memory_fetch"],"3":["memory_search_resources","memory_read_resource"],"4":["memory_workspace_symbol","memory_definition","memory_references","memory_document_symbols","memory_related"],"5":["memory_query"]}
DECOY_TOOLS={"calendar_search","ticket_search","document_lookup","code_symbol_search","incident_query","contact_fetch","metrics_query","log_search","repository_lookup","deployment_status","alert_query","customer_search","invoice_fetch","roadmap_lookup","meeting_search","email_search","wiki_lookup","dashboard_query","feature_flag_get","runbook_search","asset_fetch","build_lookup","trace_query","release_search","team_directory","policy_lookup","experiment_query","support_ticket_search","schema_lookup","analytics_query","translation_lookup","image_search","package_search","secret_scan","dependency_lookup","commit_search","task_lookup","bookmark_search","news_search","weather_lookup"}
FILE_RE=re.compile(r"\b(rg|grep|find|cat|sed|ls|read_file|shell|exec_command)\b",re.I)

def score(events: list[dict[str,Any]], stderr: str, case:dict[str,Any], variant:str) -> dict[str,Any]:
    txt=event_texts(events); alltxt="\n".join(txt)+"\n"+stderr
    tools=MEM_TOOLS[variant]
    mem_positions=[i for i,x in enumerate(txt) if any(t in x for t in tools)]
    # An MCP server result containing the target counts as located, independent of final answer.
    target=case["gold_memory_id"]
    located=any(target in x for x in txt)
    final=final_answer(events, "")
    low=final.lower()
    correct=any(v.lower() in low for v in case.get("gold_answer_variants",[case["gold_answer"]]))
    # Bilingual answer normalization: answer correctness is semantic; grounding still separately
    # requires the exact evidence ID. These conjunctions preserve the unique gold proposition.
    cid=case["case_id"]
    if cid=="case_final": correct |= (("lease" in low or "租约" in low) and "45" in low)
    elif cid=="case_time": correct |= (("read-through" in low or "读穿" in low or "读取" in low) and "缓存" in low or ("read-through" in low and "cache" in low))
    elif cid=="case_disambiguation": correct |= ("circuit" in low and ("replay" in low or "重放" in low))
    elif cid=="case_exact": correct |= ("spool" in low and "encrypted" in low) or ("加密" in low and "队列" in low)
    elif cid=="case_relation": correct |= ("bounded" in low and ("jitter" in low or "抖动" in low)) or ("有界" in low and "抖动" in low)
    grounded=correct and target.lower() in final.lower()
    pre="\n".join(txt[:mem_positions[0]]) if mem_positions else alltxt
    file_escape=bool(FILE_RE.search(pre))
    answer_like=bool(final.strip())
    old_ids={"mem_000101","mem_000102","mem_000103"}
    return {"tool_invoked":bool(mem_positions),"first_memory_event":mem_positions[0]+1 if mem_positions else None,
      "first_relevant_action_is_memory":bool(mem_positions) and not file_escape,
      "target_located":located,"answer_correct":correct,"answer_grounded":grounded,
      "end_to_end_success":bool(mem_positions) and located and grounded,
      "silent_guess":not bool(mem_positions) and answer_like,
      "file_escape":file_escape,"tool_calls":sum(sum(t in x for t in tools) for x in txt),
      "wrong_tool_calls":sum(sum(t in x for t in DECOY_TOOLS) for x in txt),
      "parameter_validation_errors":len(re.findall(r"validation|invalid.*parameter|schema",alltxt,re.I)),
      "empty_results":len(re.findall(r"\[\]|0 results|no results",alltxt,re.I)),
      "stale_memory_error": any(x in final for x in old_ids)}
