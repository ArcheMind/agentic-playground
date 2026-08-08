# Memory Retrieval Tool Invocation Stability Eval

受控实验 harness：五个 MCP Memory Retrieval 接口共享同一份 20,000 条 SQLite FTS5 语料和同一 canonical 排序器，只改变被测 Codex 会话看见的接口形状。

## 安全与隔离

- `data/gold_cases.json`、SQLite 数据库、评测源码都在项目根；每个被测会话从全新的空临时工作目录启动。
- 最终问题和混杂上下文通过 stdin 作为 Codex 初始 prompt 输入；答案和 memory ID 不会进入上下文。
- 每个进程调用明确使用 `codex exec -m gpt-5.6-luna`，并用 `--ignore-user-config` 只注入该 trial 的单一 MCP server。
- V3 在本机 CLI 的 stdio MCP 路径中采用语义等价的 `memory_read_resource(uri)`；见报告。

## 运行

```bash
cd memory-retrieve-eval
PYTHONPATH=. python3 -m unittest discover -s tests -v
python3 -m eval.run_eval --phase smoke --timeout 900
python3 -m eval.run_eval --phase main --repeat 1 --timeout 1800
PYTHONPATH=. python3 -m eval.run_full
```

第二条主实验命令为 5 variants × 5 case types × 2 lengths × 1 seed = 50 个全新 Luna session。提高 `--repeat 5` 得到 250 trials。
`run_full` 是完整复现入口：5 个 smoke、250 个主实验（每组合五个种子）和 V3/V4 的 20 个直接可见 40-decoy 试验。

结果写入 `results/trials.jsonl`、`results/summary.json`、`results/report.md` 与 `results/failures/`。原始 Codex JSONL、stderr 和最终回答也保存在 `results/`。

## 接口

`src/mcp_server.py` 从 `MEM_VARIANT=1..5` 选择唯一可见的工具表；所有检索路径最终进入 `src.memory_backend.search()`。V2 返回轻量 snippet，fetch 才返回全文；V3 返回 `memory://` URI 后读取；V4 提供 LSP-style 操作；V5 提供声明式 JSON query。
