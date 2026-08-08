from __future__ import annotations
import json
from pathlib import Path
from eval.run_eval import report
ROOT=Path(__file__).resolve().parents[1]
def main():
    results=ROOT/"results"; rows=[]
    for p in sorted((results/"individual").glob("*.json")):
        r=json.loads(p.read_text(encoding="utf-8"))
        # Keep pre-calibration artifacts on disk but do not mix them into the controlled ranking.
        if r.get("estimation_version") == "chars_div_1.33_calibrated_v2" or r.get("condition") == "explicit-control": rows.append(r)
    (results/"trials.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")
    report(rows,results); print(json.dumps({"trials":len(rows)},ensure_ascii=False))
if __name__=="__main__": main()
