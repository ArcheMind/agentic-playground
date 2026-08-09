# Backlog

## P0 — Round 3:MCP → Python API 的 A/D 对比(已定为下一步,2026-08-08)

给 Cloudflare Code Mode / Anthropic code-execution-with-MCP 的说法做受控定价:
同一个工具面,tool-calling 形态 vs Python API 形态。

设计要点(已讨论定型的部分):
- 合成一个 "pm-api" MCP server,覆盖现有 xl 数据集,端点刻意做成典型窄 API 形:
  list/get-by-id/带分页的 search,无 bulk export,无查询语言——让多跳任务自然产生
  N+1 组合压力。
- **两个条件都禁止直接读数据文件**,只能走 API(否则退化回 B/D)。
- A_mcp:窄工具经 tool-calling 暴露(pi 无内置 MCP——docs/usage.md 明确说核心不含 MCP,
  需要用 extension 桥接;或换 codex CLI 但会引入 harness 混淆,倾向 pi extension 桥接)。
- D_mcp:同一 server 桥成 IPython 命名空间里的 Python 函数,前缀示范一次组合调用
  (循环 + 变量持有中间结果)。
- 任务复用 8 模板(需重新验证经 API 面可满足),指标加一项:底层 API 调用次数。
- 预测:A_mcp 因 N+1 出现轮数/上下文爆炸,A/D 差距应远大于数据分析场景的 3.3×。

## P1

- 更难任务层级(写操作、多步依赖、需中间验证),打破正确率天花板,让条件间能力差异可测。
- B/B0 的 2×2 消融(变量示范 × 批处理提示词)。
- 第二模型复验(copilot claude-sonnet-4.6 现成;优先级被 Round 3 挤后)。
- 正式 write-up(方法/对照/局限,可外发)。

## 已知事实(免重查)

- pi 0.81.1 无内置 MCP(设计取向,docs/usage.md);工具扩展走 `defineTool` + `pi.registerTool`。
- OpenRouter deepseek-v4-flash 偶发 content:null,d_agent 已做跳过重试。
- zsh glob 无匹配会使 `rm ... && ...` 短路(踩过一次,run_eval 没跑成)。
