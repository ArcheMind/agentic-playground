"""One-command sequential reproduction: smoke, main repetitions, then direct-visible decoys."""
from __future__ import annotations
import json
from pathlib import Path
from src.corpus_generator import CASES, build
from eval.codex_runner import run_trial
from eval.collect_results import main as collect

ROOT=Path(__file__).resolve().parents[1]
def save(r):
    d=ROOT/"results"/"individual"; d.mkdir(parents=True,exist_ok=True)
    (d/(r["trial_id"]+".json")).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
def main():
    build(ROOT); out=ROOT/"results"; out.mkdir(exist_ok=True)
    # Fresh seeds avoid overwriting previously saved independent sessions.
    for v in range(1,6): save(run_trial(CASES[0],str(v),16384,9000+v,True,out,1800))
    for repeat in range(5):
        for v in range(1,6):
            for ci,c in enumerate(CASES):
                for t in (65536,262144): save(run_trial(c,str(v),t,10000+repeat*100+v*10+ci,False,out,1800))
    for v in ("3","4"):
        for ci,c in enumerate(CASES):
            for t in (65536,262144): save(run_trial(c,v,t,20000+int(v)*100+ci*10+t//65536,False,out,1800,noise=True))
    collect()
if __name__=="__main__": main()
