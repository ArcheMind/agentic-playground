# Memory Retrieval Eval Backlog

## P0 — 让结论可重复、可推广

- [ ] 用 `--repeat 5` 完成主实验（250 个主 trial），为每个指标给出置信区间；当前结论基于每个组合 1 个 seed。
- [ ] 在支持 deferred tools / 原生 Tool Search 的 Codex 环境中，完成第二阶段的 Tool Search 条件；当前仅完成 40 个无关工具直接可见条件。
- [ ] 用目标模型的正式 tokenizer 替换当前经 Codex usage 校准的 chars/1.33 上下文估算，并记录“生成上下文 token”与“会话总 input token”。

## P1 — 完善接口比较

- [ ] 在 Codex MCP runner 稳定支持 Resource read 后，把 V3 的 `memory_read_resource(uri)` 兼容工具替换为真实 MCP Resource read。
- [ ] 为 V2 单列「search 命中但未 fetch」指标，区分 snippet 作答和完整证据读取。
- [ ] 把 V4 的 symbol/definition/references 映射扩展为真实实体索引，而非当前共享 lexical ranker 的最小实验实现。
- [ ] 扩展关系/多跳 case：至少包含项目 → 组件 → superseding decision 的显式两跳证据链。

## P2 — 评分与失效分析

- [ ] 为中英文回答建立可审计的语义判分集，降低手工别名规则对 `answer_correct` 的影响。
- [ ] 将 `empty_results` 改为仅统计工具返回空候选，避免把记忆 JSON 内的空关系数组计入。
- [ ] 汇总首次动作、错误工具调用和 superseded-memory 误用的逐 case 混淆矩阵。
- [ ] 为每种失败自动生成精简调用轨迹（prompt 末尾、工具序列、候选 ID、最终答案），便于人工复核。

## 当前决策

在现有数据中，优先继续验证 V3（Resource URI → Read）：它与 V4/V5 的主实验稳定性并列第一，但 Silent Guess 更低，并在 40 工具干扰下保持 100% 调用率。
