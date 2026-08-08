# Context-as-Code Eval

受控实验:同一份项目管理数据集、同一组查询任务,只改变上下文的表示形式与操作接口,比较上下文利用效率。

## 三个条件

| | 上下文表示 | 操作接口 |
|---|---|---|
| A 传统 CLI+skill | JSON 文件 + skill 文档 + 内联 JSON 概览 | pi 内置 read/bash 工具 |
| B context-as-code | 伪造的 IPython 会话记录(assistant `eval()` 调用 + 真实返回值) | 单一 `eval` 工具,持久 Python 命名空间 |
| C 单发代码生成 | B 的会话记录渲染为纯文本 transcript | 无 Agent:单次 chat completion 输出代码,harness 代为执行,不重试 |

B 的核心构造:system prompt 之后所有 assistant 消息都是 `eval` 工具调用,其中前若干条是 harness 伪造的"它自己之前的探索"(输出由 kernel 真实执行产生),状态只通过这些调用的返回值暴露,不存在文本格式的状态 dump。

## 规模与信息对齐

- small(3 teams/10 users/6 projects/40 tasks/60 events):全量数据在上下文中可见(A 内联 JSON = B 完整 repr = C transcript)。
- large(20/150/45/1200/3000):上下文只给 schema 级概览(counts + 每集合前 2 条 + 枚举值),必须通过操作接口检索计算。

## 模型

`deepseek/deepseek-v4-flash` via OpenRouter,三条件统一。A/B 走 pi(`~/.pi/agent/models.json` 中的 openrouter provider),C 直连 chat completions。

## 运行

```bash
python3 eval/run_eval.py --reps 3 --workers 4   # 144 trials,断点续跑(跳过已有 results/*.json)
python3 eval/summarize.py                        # 生成 results/summary.json + report.md
```

单发调试:`python3 eval/run_trial.py --cond B --scale large --task t6_commenters --rep 99`

## 指标

- ctx_tokens = input + cacheRead(所有 assistant 轮求和;上下文利用效率的直接度量)
- accuracy:程序判分(ANSWER 协议行;数值容差、集合相等、字符串 casefold)
- turns / tool_calls / tool_error_trials / no_code_trials(C 未按协议输出代码)/ timeouts / cost

## 结构

- `src/gen_state.py` 确定性状态生成;`src/tasks.py` 8 个任务模板(过滤/聚合/多跳),gold 程序计算,不可满足即断言失败
- `src/kernel.py` 持久 eval kernel(IPython 显示语义,stderr 记录全部原始进出)
- `src/render.py` 三种渲染 + 系统提示词;`src/forge_session.py` 伪造 pi session JSONL
- `ext/eval-tool.ts` pi 扩展:`eval` 工具桥接 kernel(空闲时 unref,防止挂住 pi 退出)
- `eval/run_trial.py` 单 trial;`eval/run_eval.py` 矩阵;`eval/score.py` 判分;`eval/summarize.py` 汇总

## 已知边界

- pi 对 A/B 注入自身的工具说明与消息封装,无法完全剥离;C 无此开销,故 C 与 A/B 的差值同时包含"agent loop 开销"与"harness 开销"。
- forged usage 字段为零值占位,统计只累加本次运行新产生的 assistant 消息(message_end 事件)。
- OpenRouter 会路由到不同上游(DeepInfra/DigitalOcean 等),存在轻微供应商方差。
