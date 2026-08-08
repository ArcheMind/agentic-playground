"""Run one fresh Codex session; designed for schedulers with short command wall limits."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from src.corpus_generator import CASES, build
from eval.codex_runner import run_trial

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(); p.add_argument("--variant",required=True,choices=list("12345")); p.add_argument("--case",type=int,default=0,choices=range(5)); p.add_argument("--tokens",type=int,required=True); p.add_argument("--seed",type=int,required=True); p.add_argument("--explicit",action="store_true"); p.add_argument("--noise",action="store_true"); p.add_argument("--timeout",type=int,default=1800); a=p.parse_args()
    build(ROOT); cases=CASES; results=ROOT/"results"; results.mkdir(exist_ok=True); (results/"individual").mkdir(exist_ok=True)
    r=run_trial(cases[a.case],a.variant,a.tokens,a.seed,a.explicit,results,a.timeout,a.noise)
    (results/"individual"/(r["trial_id"]+".json")).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(r,ensure_ascii=False))
if __name__=="__main__": main()
