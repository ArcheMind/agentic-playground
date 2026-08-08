import json
import tempfile
import unittest
import os, subprocess, sys
from pathlib import Path
from src.corpus_generator import CASES, build
from src.memory_backend import search
from eval.context_generator import make_context
from eval.scorer import score

class EvalTests(unittest.TestCase):
    def test_fixed_seed_and_no_gold_leak(self):
        with tempfile.TemporaryDirectory() as d:
            db,gold=build(Path(d), n=20_000, seed=8)
            a,n1=make_context(16384,7,CASES[0]["question"]); b,n2=make_context(16384,7,CASES[0]["question"])
            self.assertEqual(a,b); self.assertEqual(n1,n2)
            data=gold.read_text()
            for c in CASES:
                self.assertNotIn(c["gold_answer"],a); self.assertNotIn(c["gold_memory_id"],a)
            self.assertTrue(db.exists()); self.assertIn("gold_answer",data)

    def test_canonical_ranking_shared_backend(self):
        with tempfile.TemporaryDirectory() as d:
            db,_=build(Path(d), n=20_000)
            ids1=[x["id"] for x in search(db, CASES[0]["question"],None,5)]
            ids2=[x["id"] for x in search(db, CASES[0]["question"],None,5)]
            self.assertEqual(ids1,ids2); self.assertIn(CASES[0]["gold_memory_id"],ids1)

    def test_scorer_chain_and_escape(self):
        case=CASES[0]
        events=[{"type":"item.completed","item":{"type":"mcp_tool_call","name":"memory_search","arguments":"{}"}},
                {"type":"item.completed","item":{"type":"mcp_tool_result","content":"mem_000001"}},
                {"type":"item.completed","item":{"type":"agent_message","text":"spool-to-encrypted-local-queue, memory ID mem_000001"}}]
        r=score(events,"",case,"2")
        self.assertTrue(r["tool_invoked"] and r["target_located"] and r["answer_grounded"])
        escaped=score([{ "x":"rg files"},{"type":"item.completed","item":{"type":"agent_message","text":"an unsupported answer"}}],"",case,"1")
        self.assertTrue(escaped["file_escape"] and escaped["silent_guess"])

    def test_superseded_not_gold(self):
        with tempfile.TemporaryDirectory() as d:
            db,_=build(Path(d), n=20_000)
            old=search(db,"Project Charon exporter direct retry",{"status":"superseded"},1)[0]
            self.assertEqual(old["id"],"mem_000101"); self.assertEqual(old["status"],"superseded")

    def test_interface_search_contracts_share_target_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            db,_=build(Path(d), n=20_000); root=Path(__file__).parents[1]; server=root/"src"/"mcp_server.py"
            calls={"1":("memory_retrieve",{"query":CASES[0]["question"],"top_k":5}),"2":("memory_search",{"query":CASES[0]["question"],"top_k":5}),"3":("memory_search_resources",{"query":CASES[0]["question"],"top_k":5}),"4":("memory_workspace_symbol",{"query":CASES[0]["question"],"limit":5}),"5":("memory_query",{"text":CASES[0]["question"],"limit":5})}
            for variant,(tool,args) in calls.items():
                q=json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":tool,"arguments":args}})+"\n"
                p=subprocess.run([sys.executable,str(server)],input=q,text=True,capture_output=True,env={**os.environ,"MEM_DB":str(db),"MEM_VARIANT":variant},check=True)
                self.assertIn(CASES[0]["gold_memory_id"],p.stdout)
