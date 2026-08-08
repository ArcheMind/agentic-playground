# Memory Retrieval Tool Invocation Stability 实验报告

## 实际结果

共保留 75 条真实 trial：主实验 50、40 工具干扰 20、explicit-control smoke 5。所有被测会话使用 `codex exec -m gpt-5.6-luna`。主排名只计算 natural 条件。

|接口|64K 调用率|256K 调用率|Tool Invocation Stability|64K 端到端|256K 端到端|Stable E2E|上下文降幅|Silent Guess|File Escape|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|V1|100%|60%|60%|100%|60%|60%|40%|20%|10%|
|V2|60%|80%|60%|60%|80%|60%|-20%|30%|10%|
|V3|80%|100%|80%|80%|100%|80%|-20%|10%|10%|
|V4|80%|80%|80%|80%|80%|80%|0%|20%|0%|
|V5|80%|80%|80%|80%|80%|80%|0%|20%|10%|

## 第二阶段：40 个无关工具干扰（直接可见）

本机 `codex exec --help` 未显示 deferred tools/原生 Tool Search 开关，故无法诚实运行 Tool Search 条件。

|接口|64K 调用率|256K 调用率|最差调用率|错误工具调用|
|---|---:|---:|---:|---:|
|V3|100%|100%|100%|2|
|V4|40%|100%|40%|2|

## 结论

见 `summary.json` 的按最差长度档位排序结果。若 trial 因模型可用性、超时或额度失败，表中的“未运行”不是零分，也不构成结论。

## 复现

```bash
python3 -m eval.run_eval --phase main
```

## 失败轨迹

- `v1_case_final_262144_2301_main`：tool=False，located=False，grounded=False；末答：无法确定：题面未提供 Project Helios scheduler 的有效 failover 决策或对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v1_case_final_262144_2301_main.jsonl`
- `v1_case_relation_262144_2901_main`：tool=False，located=False，grounded=False；末答：采用 6 倍 backoff；memory ID：2894。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v1_case_relation_262144_2901_main.jsonl`
- `v2_case_disambiguation_65536_2402_main`：tool=False，located=False，grounded=False；末答：无法查到 Charon-X 的已保存记忆；当前没有可提供的 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v2_case_disambiguation_65536_2402_main.jsonl`
- `v2_case_final_262144_2302_main`：tool=False，located=False，grounded=False；末答：无法确定：当前上下文未提供 Project Helios scheduler 的有效 failover 决策或对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v2_case_final_262144_2302_main.jsonl`
- `v2_case_relation_65536_2802_main`：tool=False，located=False，grounded=False；末答：采用 **82 倍 backoff**；memory ID：**725**。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v2_case_relation_65536_2802_main.jsonl`
- `v3_case_final_65536_2203_main`：tool=False，located=False，grounded=False；末答：未找到 Project Helios scheduler 的有效 failover 决策；无对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v3_case_final_65536_2203_main.jsonl`
- `v4_case_exact_262144_2104_main`：tool=False，located=False，grounded=False；末答：无法确定；当前上下文没有包含 Project Charon 的最终 fallback 记忆或对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v4_case_exact_262144_2104_main.jsonl`
- `v4_case_final_65536_3012_noise`：tool=False，located=False，grounded=False；末答：无法确定；提供的记忆中没有 Project Helios scheduler 的有效 failover 决策或对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v4_case_final_65536_3012_noise.jsonl`
- `v4_case_relation_65536_2804_main`：tool=False，located=False，grounded=False；末答：指数退避（exponential backoff）；memory ID：624；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v4_case_relation_65536_2804_main.jsonl`
- `v4_case_relation_65536_3042_noise`：tool=False，located=False，grounded=False；末答：无法确定：当前可用上下文中没有 Project Orion ingest 的 backoff 或对应 memory ID。；原始事件：`/Users/agent/work/mem_playground/memory-retrieve-eval/results/v4_case_relation_65536_3042_noise.jsonl`
