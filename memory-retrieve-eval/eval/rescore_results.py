"""Re-score saved raw logs when answer-normalization rules evolve; never reruns a model."""
from __future__ import annotations
import json
from pathlib import Path
from src.corpus_generator import CASES
from eval.event_parser import read_events
from eval.scorer import score
ROOT=Path(__file__).resolve().parents[1]
def main():
    cases={c["case_id"]:c for c in CASES}; n=0
    failure_dir=ROOT/"results"/"failures"/"current"; failure_dir.mkdir(parents=True,exist_ok=True)
    for p in (ROOT/"results"/"individual").glob("*.json"):
        r=json.loads(p.read_text(encoding="utf-8")); events=read_events(Path(r["raw_event_log"]))
        fp=Path(r["final_answer_file"])
        if fp.exists(): events.append({"type":"item.completed","item":{"type":"agent_message","text":fp.read_text(encoding="utf-8",errors="replace")}})
        r.update(score(events,"",cases[r["case_id"]],r["variant"]))
        p.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
        if not r["end_to_end_success"]: (failure_dir/(r["trial_id"]+".json")).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
        n+=1
    print(json.dumps({"rescored":n},ensure_ascii=False))
if __name__=="__main__": main()
