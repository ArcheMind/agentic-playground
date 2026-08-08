from __future__ import annotations
import argparse, json, shutil
from collections import defaultdict
from pathlib import Path
from src.corpus_generator import CASES, build
from eval.codex_runner import run_trial

ROOT=Path(__file__).resolve().parents[1]
def report(rows:list[dict], dest:Path):
    main=[r for r in rows if r["condition"]=="main"]
    controls=[r for r in rows if r["condition"]=="explicit-control"]
    variants={str(i):[] for i in range(1,6)}
    for r in main: variants[r["variant"]].append(r)
    summary={"model":"gpt-5.6-luna","ranking":[],"notes":["Long-context sizing uses calibrated chars/1.33 estimation for the generated mixed material; every trial records Codex's actual total input/output usage.","Variant 3 uses memory_read_resource compatibility tool because this CLI's stdio MCP path did not expose a stable resource-read action.","This Codex CLI help exposes no native deferred-tool/Tool Search condition, so phase two reports direct visibility with 40 decoy tools only."]}
    lines=["# Memory Retrieval Tool Invocation Stability 实验报告","","## 实际结果","",f"共保留 {len(rows)} 条真实 trial：主实验 {len(main)}、40 工具干扰 {len([r for r in rows if r['condition']=='noise-direct'])}、explicit-control smoke {len(controls)}。所有被测会话使用 `codex exec -m gpt-5.6-luna`。主排名只计算 natural 条件。", "", "|接口|64K 调用率|256K 调用率|Tool Invocation Stability|64K 端到端|256K 端到端|Stable E2E|上下文降幅|Silent Guess|File Escape|", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for v,rs in variants.items():
        by={k:[x for x in rs if x["context_target_tokens"]==k] for k in (65536,262144)}
        rate=lambda arr,key: sum(bool(x[key]) for x in arr)/len(arr) if arr else None
        inv=[rate(by[k],"tool_invoked") for k in (65536,262144)]; e2e=[rate(by[k],"end_to_end_success") for k in (65536,262144)]
        st=min(x for x in inv if x is not None) if all(x is not None for x in inv) else None
        se=min(x for x in e2e if x is not None) if all(x is not None for x in e2e) else None
        item={"variant":v,"trials":len(rs),"invocation_64k":inv[0],"invocation_256k":inv[1],"tool_invocation_stability":st,"e2e_64k":e2e[0],"e2e_256k":e2e[1],"stable_end_to_end":se,"context_degradation":(e2e[0]-e2e[1]) if None not in e2e else None,"silent_guess_rate":rate(rs,"silent_guess"),"file_escape_rate":rate(rs,"file_escape"),"calls_per_success":(sum(x["tool_calls"] for x in rs if x["end_to_end_success"])/sum(bool(x["end_to_end_success"]) for x in rs)) if any(x["end_to_end_success"] for x in rs) else None}
        summary["ranking"].append(item)
        fmt=lambda x:"未运行" if x is None else f"{x:.0%}"
        lines.append("|V%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|"%(v,fmt(inv[0]),fmt(inv[1]),fmt(st),fmt(e2e[0]),fmt(e2e[1]),fmt(se),fmt(item["context_degradation"]),fmt(item["silent_guess_rate"]),fmt(item["file_escape_rate"])))
    summary["ranking"].sort(key=lambda x:(x["tool_invocation_stability"] is not None,x["tool_invocation_stability"] or -1,x["stable_end_to_end"] or -1),reverse=True)
    summary["smoke"]={"trials":len(controls),"end_to_end_success_rate":(sum(bool(r["end_to_end_success"]) for r in controls)/len(controls)) if controls else None}
    noise=[r for r in rows if r["condition"]=="noise-direct"]
    if noise:
        summary["tool_interference"]=[]; lines += ["", "## 第二阶段：40 个无关工具干扰（直接可见）", "", "本机 `codex exec --help` 未显示 deferred tools/原生 Tool Search 开关，故无法诚实运行 Tool Search 条件。", "", "|接口|64K 调用率|256K 调用率|最差调用率|错误工具调用|", "|---|---:|---:|---:|---:|"]
        for v in sorted({r["variant"] for r in noise}):
            rs=[r for r in noise if r["variant"]==v]; by={k:[x for x in rs if x["context_target_tokens"]==k] for k in (65536,262144)}
            iv=[rate(by[k],"tool_invoked") for k in (65536,262144)]; wrong=sum(x.get("wrong_tool_calls",0) for x in rs)
            item={"variant":v,"trials":len(rs),"invocation_64k":iv[0],"invocation_256k":iv[1],"tool_invocation_stability":min(iv),"wrong_tool_calls":wrong}
            summary["tool_interference"].append(item); lines.append("|V%s|%s|%s|%s|%d|"%(v,fmt(iv[0]),fmt(iv[1]),fmt(min(iv)),wrong))
    lines += ["", "## 结论", "", "见 `summary.json` 的按最差长度档位排序结果。若 trial 因模型可用性、超时或额度失败，表中的“未运行”不是零分，也不构成结论。", "", "## 复现", "", "```bash", "python3 -m eval.run_eval --phase main", "```"]
    failures=[r for r in rows if not r["end_to_end_success"]]
    if failures:
        lines += ["", "## 失败轨迹", ""]
        for r in failures[:10]:
            f=Path(r["final_answer_file"]); answer=f.read_text(encoding="utf-8",errors="replace").replace("\n"," ")[:180] if f.exists() else "（无最终回答）"
            lines.append(f"- `{r['trial_id']}`：tool={r['tool_invoked']}，located={r['target_located']}，grounded={r['answer_grounded']}；末答：{answer}；原始事件：`{r['raw_event_log']}`")
    (dest/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    (dest/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--phase",choices=["smoke","main"],default="smoke"); ap.add_argument("--repeat",type=int,default=1); ap.add_argument("--timeout",type=int,default=900); args=ap.parse_args()
    build(ROOT); gold=CASES
    results=ROOT/"results"; results.mkdir(exist_ok=True); (results/"failures").mkdir(exist_ok=True)
    rows=[]
    jobs=[]
    if args.phase=="smoke": jobs=[(str(v),gold[0],16384,100+v,True) for v in range(1,6)]
    else:
        jobs=[(str(v),c,t,1000+r*100+v*10+i,False) for r in range(args.repeat) for v in range(1,6) for i,c in enumerate(gold) for t in (65536,262144)]
    for v,c,t,s,explicit in jobs:
        rec=run_trial(c,v,t,s,explicit,results,args.timeout); rows.append(rec)
        if not rec["end_to_end_success"]:
            (results/"failures"/(rec["trial_id"]+".json")).write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding="utf-8")
        # Checkpoint after every isolated session: a long-context quota/timeout cannot erase prior trials.
        (results/"trials.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
        report(rows,results)
        print(json.dumps({"checkpoint":len(rows),"trial":rec["trial_id"],"status":rec["status"]},ensure_ascii=False),flush=True)
    print(json.dumps({"trials":len(rows),"results":str(results)},ensure_ascii=False))
if __name__=="__main__": main()
