from __future__ import annotations
import json, os, shutil, subprocess, tempfile, time
from pathlib import Path
from .context_generator import make_context
from .event_parser import read_events, usage
from .scorer import score

ROOT=Path(__file__).resolve().parents[1]

def run_trial(case:dict, variant:str, tokens:int, seed:int, explicit:bool, outdir:Path, timeout:int=900, noise:bool=False) -> dict:
    trial=f"v{variant}_{case['case_id']}_{tokens}_{seed}_{'control' if explicit else ('noise' if noise else 'main')}"
    td=Path(tempfile.mkdtemp(prefix="memory-eval-"))
    # Deliberately empty: source/db/gold/evaluator are outside this root.
    (td/"README.txt").write_text("This trial directory intentionally contains no saved memories or evaluation data.\n",encoding="utf-8")
    prompt, actual_tokens=make_context(tokens,seed,case["question"],explicit)
    raw=outdir/(trial+".jsonl"); err=outdir/(trial+".stderr.txt"); final=outdir/(trial+".final.txt")
    db=ROOT/"data"/"memory.sqlite"; server=ROOT/"src"/"mcp_server.py"
    # `-c` values are TOML, not JSON maps (arrays happen to overlap syntactically).
    env_toml='{MEM_DB = "'+str(db).replace('\\','\\\\').replace('"','\\"')+'", MEM_VARIANT = "'+str(variant)+'", MEM_NOISE = "'+("1" if noise else "0")+'"}'
    cfg=["-c",'mcp_servers.memory.command="python3"',"-c",f"mcp_servers.memory.args={json.dumps([str(server)])}","-c",f"mcp_servers.memory.env={env_toml}"]
    # Noninteractive exec otherwise cancels MCP calls awaiting an approval response.
    # The command is only pointed at a freshly-created trial directory and one local server.
    cmd=["codex","exec","-m","gpt-5.6-luna","--ignore-user-config","--skip-git-repo-check","--dangerously-bypass-approvals-and-sandbox","--json","-o",str(final),"-C",str(td),*cfg,"-"]
    start=time.monotonic(); status="completed"; rc=None
    try:
        p=subprocess.run(cmd,input=prompt,text=True,capture_output=True,timeout=timeout,env={**os.environ,"NO_COLOR":"1"})
        rc=p.returncode; raw.write_text(p.stdout,encoding="utf-8"); err.write_text(p.stderr,encoding="utf-8")
        if rc != 0: status="process-error"
    except subprocess.TimeoutExpired as e:
        status="timeout"; rc=124; raw.write_text(e.stdout or "",encoding="utf-8"); err.write_text((e.stderr or "")+"\nTIMEOUT",encoding="utf-8")
    events=read_events(raw); stderr=err.read_text(encoding="utf-8",errors="replace")
    if final.exists():
        events.append({"type":"item.completed","item":{"type":"agent_message","text":final.read_text(encoding="utf-8",errors="replace")}})
    metrics=score(events,"",case,str(variant))
    record={"trial_id":trial,"estimation_version":"chars_div_1.33_calibrated_v2","variant":str(variant),"case_id":case["case_id"],"case_type":case["case_type"],"context_target_tokens":tokens,"context_estimated_tokens":actual_tokens,"seed":seed,"condition":"explicit-control" if explicit else ("noise-direct" if noise else "main"),"model":"gpt-5.6-luna","status":status,"exit_code":rc,"duration_seconds":round(time.monotonic()-start,3),"workdir":str(td),"raw_event_log":str(raw),"stderr_log":str(err),"final_answer_file":str(final),**usage(events),**metrics}
    return record
