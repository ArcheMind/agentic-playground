# Jev vs cached LLM decisions

96 synthetic policy decisions per model. Same rule text and samples; 288 formal requests.

| Model / route | Judgment error rate | USD / 1,000 decisions¹ | Mean completion | p95 |
|---|---:|---:|---:|---:|
| Jev 1.14 / public API, no cache | 11.5% (11/96) | $0.923 | 257 ms | 391 ms |
| GPT-5.6 Luna / Codex subscription SSE | 29.2% (28/96) | $0.623 | 1,619 ms | 2,318 ms |
| DeepSeek Flash / public API, cached | 18.8% (18/96) | $0.204 | 1,187 ms | 1,487 ms |

¹ Actual token counters × public API prices, including cache misses and output. Not invoices. Luna is a hypothetical API-price equivalent, not a subscription per-request charge. Flash uses verified off-peak pricing. The routes differ; this is not a paid-Luna-API latency comparison.

| Cache evidence | Luna | Flash |
|---|---:|---:|
| Formal requests with ≥85% input cached | 95/96 | 96/96 |
| Stable cached tokens / request | 19,200 | 20,608 |
| Mean uncached tokens, verified-cache subset | ~935 | ~922 |
| Verified-cache subset USD / 1,000 | $0.587 | $0.204 |

Format errors: **0/288**. API errors: **0/288**. All reported errors are wrong judgments.

## Reproduce the published numbers offline

```sh
make verify
```

Python standard library only; no credentials, network, or API requests. Checks the original archive checksum, every archived file hash, sealed dataset/runner/generator hashes, all 288 raw requests, labels, token arithmetic, costs, latency statistics, and Luna first-text timing. Re-executes the frozen original analysis, including the registered 10,000 paired bootstrap resamples. Float comparison tolerates Python-version summation rounding.

## Run a new live experiment

Requires Python ≥3.10, Node ≥22, TypeSafe and DeepSeek credentials, and an existing authorized Pi Codex subscription login with access to `gpt-5.6-luna`.

```sh
make setup
make prepare RUN=20261116-my-machine-01

# Load TYPESAFE_API_KEY and DEEPSEEK_API_KEY from your credential manager.
# Pi auth defaults to ~/.pi/agent/auth.json; override with PI_AUTH_FILE.
make preflight RUN=20261116-my-machine-01
make benchmark RUN=20261116-my-machine-01
make analyze RUN=20261116-my-machine-01
```

`make` defaults to offline verification. Only explicit `preflight` and `benchmark` targets call model APIs. `OPENAI_API_KEY` never changes the selected route: this reproduction supports only the measured Codex subscription channel for Luna. `PI_AI_DIR` may point to another installed `pi-ai/dist` directory; otherwise the pinned npm package is used.

Use a new `RUN` for every experiment. The name becomes the prefix namespace and sample-nonce namespace; reusing the old samples would contaminate the cache test. Preparation refuses an existing run directory; measurement refuses existing formal results. Keep the same `RUN` across the four live commands. If `python3` is older than 3.10, select your interpreter with `make setup PYTHON=python3.14`; subsequent commands use `.venv/bin/python` automatically.

The live runner retains the measured models, 96 cases, seed, rule catalog, six interleaved orders, warmup protocol and analysis. It replaces the original machine-specific module path and namespace. These portable scripts are **not** the frozen scripts that produced the published results; those remain in the archive. The runner refuses weekday Flash peak windows rather than silently applying off-peak prices. Future model retirement, credential expiry, changed usage schemas, nonzero reasoning, or cache writes may stop the run and require an explicit new protocol; no fallback model or selective retry is implemented.

## Task and configuration

| Item | Recorded run |
|---|---|
| Rule prefix | 19,414 o200k tokens; 161 service policies |
| Dynamic sample | 686–722 o200k tokens; unique nonce first |
| Answers | P0 / P1 / P2 / P3; 24 cases each |
| Execution | One request at a time; three blocks of 32; six balanced model orders |
| Warmups | Jev 2; Luna 3; Flash 3; excluded from formal results |
| Output | Native Jev Choice; JSON object for Luna / Flash |
| Reasoning | Luna explicit `none`; Flash explicit `disabled` |
| Observed output tokens | Jev 50, Luna 13, Flash 6 |
| Measured window | 2026-11-16 04:40:10–04:45:05 UTC |
| Sampling | One response per case/model; no retries or post-result prompt tuning |

Same text, different tokenizers: mean input tokens were Jev 21,982; Luna 20,135; Flash 21,530.

| Error category | Cases | Jev wrong | Luna wrong | Flash wrong |
|---|---:|---:|---:|---:|
| Outage thresholds | 28 | 0 | 10 | 7 |
| Degradation thresholds | 32 | 11 | 8 | 11 |
| Resolved / nonproduction / zero impact overrides | 16 | 0 | 0 | 0 |
| Confirmed security compromise / permanent loss | 8 | 0 | 8 | 0 |
| Billing | 8 | 0 | 2 | 0 |
| Information requests | 4 | 0 | 0 | 0 |

| Luna completion timing, 96 requests | Mean | Share |
|---|---:|---:|
| Request start → first client-observed text | 1,309.4 ms | 80.9% |
| First text → completion | 309.7 ms | 19.1% |

The second row includes generation, transfer and finalization; it is not pure inter-token latency. Jev and Flash were nonstreaming, so their TTFT/ITL cannot be reconstructed from this run.

## Evidence

- [Original complete archive](results/2026-11-15.zip), [SHA-256](results/2026-11-15.zip.sha256): fixed input, raw requests/responses/events, all errors, frozen scripts, and per-file hashes. Uncompressed size: approximately 66 MB.
- [Report](results/2026-11-15/REPORT.md), [summary](results/2026-11-15/summary.json), [registered protocol](results/2026-11-15/protocol.json), [independent audit](results/2026-11-15/audit.json), [dataset manifest](results/2026-11-15/dataset-manifest.json), [price snapshot](results/2026-11-15/pricing-snapshot.json).
- The original protocol says Sunday UTC; the actual run was Monday 04:40–04:45 UTC, also off-peak. Original evidence is preserved; the correction is recorded in the report and audit.

One host, one time window, one synthetic rule-following workload. These error rates do not establish broad model quality. Server queueing, provider geography, subscription pool load and training alignment were not isolated.
