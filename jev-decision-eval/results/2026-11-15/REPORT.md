# Fixed-prefix decision benchmark

This is a new live measurement, not a reproduction of the September input. Synthetic policy decisions only. Jev and Flash use paid public APIs; Luna uses the existing Codex subscription SSE channel. The Luna route differs, so these latency results are for the observed channels and do not establish a paid-Luna-API comparison.

Measured 2026-11-16T04:40:10.670Z through 2026-11-16T04:45:05.713Z.

## Data and protocol

- One identical text prefix: 19,414 o200k tokens, 161 meaningful service policies. Same text, not individually resized for each tokenizer.
- 96 unique cases, 24 each P0/P1/P2/P3; three balanced blocks. Dynamic samples 686–722 o200k tokens, including current facts and nondecisive historical context. Independent deterministic labels; no labels in submitted samples.
- Unique namespace at prefix start and unique nonce at dynamic-sample start prevent old-prefix or full-sample reuse. Native choice for Jev, JSON mode for Luna and Flash. Reasoning explicitly disabled where available.
- One request at a time; each case sent to all three, six balanced orders. No retries or selective reruns. Warmups excluded from formal results but retained and included in all-stage costs.
- All formal requests included, regardless of cache hit or correctness. Accuracy counts failed/invalid requests as incorrect. Latency distribution below is for successful completions; failed attempts are reported separately.
- Dataset, generator and runner hashes sealed before full-prefix requests. Wilson accuracy intervals; within-block paired bootstrap (10,000) for latency comparisons. These intervals do not include between-day/provider-route variability.

## Formal results

| Provider | Correct / 96 (Wilson 95%) | Mean ms | Median ms | p90 ms | p95 ms | Cache hit % | Mean noncached tokens | Mean output tokens | Price-equivalent / decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| jev | 85/96 (80.6–93.5%) | 257.1 | 227.7 | 364.9 | 391.1 | 0.00% | 21982.3 | 50.0 | $0.00092326 |
| luna | 68/96 (61.1–79.0%) | 1619.1 | 1550.8 | 2047.3 | 2317.9 | 94.36% | 1135.1 | 13.0 | $0.00062262 |
| flash | 78/96 (72.3–87.8%) | 1187.4 | 1185.1 | 1410.0 | 1487.0 | 95.72% | 922.4 | 6.0 | $0.00020378 |

Costs use actual per-response cache-hit, cache-miss and output token counters at public prices. They are not billing invoices. Luna is an API-list-price equivalent, not a subscription per-request charge. Luna explicitly reports cache_write_tokens=0 in all formal requests, so no cache-write surcharge is added for those requests. Flash off-peak timing was checked for every successful request. Reasoning tokens are included in output totals, not double-counted.

## Paired latency comparisons

| Pair (A / B) | Paired cases | Mean ratio A/B (95% bootstrap) | Mean difference A−B ms (95% bootstrap) |
|---|---:|---:|---:|
| jev_vs_luna | 96 | 0.159 (0.147–0.171) | -1362.0 (-1427.9–-1299.3) |
| jev_vs_flash | 96 | 0.217 (0.203–0.231) | -930.2 (-969.9–-891.9) |
| luna_vs_flash | 96 | 1.364 (1.298–1.434) | 431.7 (360.9–506.8) |

## Matched verified-cache comparison

Diagnostic subset: cache provider input hit ratio >=85%. Jev is restricted to the exact same case IDs. Main results above retain all requests.

| Pair | Matched cases | Jev mean ms | Cached provider mean ms | Jev mean cost | Cached provider mean cost |
|---|---:|---:|---:|---:|---:|
| jev_vs_luna | 95 | 256.1 | 1619.6 | $0.00092326 | $0.00058661 |
| jev_vs_flash | 96 | 257.1 | 1187.4 | $0.00092326 | $0.00020378 |

## Cache behavior, failures and warmup accounting

- jev: 96/96 successful, 96/96 valid structured outputs; 0/96 formal requests reached >=85% cached input. Warmups: 2; all-stage known price-equivalent $0.090514; unknown-cost attempts: 0.
  Warmup hit tokens: 0, 0.
- luna: 96/96 successful, 96/96 valid structured outputs; 95/96 formal requests reached >=85% cached input. Warmups: 3; all-stage known price-equivalent $0.065013; unknown-cost attempts: 1.
  Warmup hit tokens: 0, 19200, 19200.
- flash: 96/96 successful, 96/96 valid structured outputs; 96/96 formal requests reached >=85% cached input. Warmups: 3; all-stage known price-equivalent $0.023230; unknown-cost attempts: 0.
  Warmup hit tokens: 0, 20608, 20608.

## Accuracy by task

| Task | Jev | Luna | Flash |
|---|---:|---:|---:|
| billing_policy | 8/8 | 6/8 | 8/8 |
| confirmed_critical | 8/8 | 0/8 | 8/8 |
| degraded_policy | 21/32 | 24/32 | 21/32 |
| information_policy | 4/4 | 4/4 | 4/4 |
| outage_policy | 28/28 | 18/28 | 21/28 |
| precedence_override | 16/16 | 16/16 | 16/16 |

## Per-block stability

| Block | Jev mean ms / accuracy | Luna mean ms / accuracy | Flash mean ms / accuracy |
|---|---:|---:|---:|
| 1 | 287.1 / 81.2% | 1705.2 / 75.0% | 1201.5 / 75.0% |
| 2 | 247.3 / 93.8% | 1559.1 / 62.5% | 1181.9 / 87.5% |
| 3 | 236.9 / 90.6% | 1592.8 / 75.0% | 1178.7 / 81.2% |

## Limits and reproducibility

- Same semantic input is preserved; tokenizer counts and native wire formats differ. Jev native choice emits probabilities while other providers emit one short JSON object. Output tokens are recorded, not forced artificially equal.
- This is a 96-case synthetic benchmark from one host and one time window, with one request per case/provider. It measures this policy-lookup workload and configured channels; it cannot establish broad model quality or production tail latency.
- Lunar subscription SSE versus direct nonstreaming APIs is a channel/transport confound. Only end-to-end completion time is compared. No claim about comparative time-to-first-token is made.
- Exact rules, examples, thresholds and service catalog remain in prefix.txt/dataset.json. Every formal raw request/response/event and error is retained under raw/. Preliminary transport errors also appear in results.jsonl. Credentials and Authorization headers are never logged.
- Flash does not always expose a reasoning token counter; zero/absent counters were additionally checked against disabled-thinking requests and empty reasoning_content. Luna exposes an explicit zero reasoning counter.
- Luna attribution counters show every dynamic input item has zero cached tokens; all hits are in fixed instructions. Its explicit cache-write counters are zero. Flash reports aggregate hit/miss counters without comparable per-field attribution.
- Actual measurement occurred Monday 2026-11-16 UTC (Sunday local), not Sunday UTC. Flash off-peak rates are verified from every request timestamp under the published weekday UTC windows; the mistaken weekday wording did not change applicable rates.
- The earlier preflight failed because JSON mode requires the word JSON in the input message; this was corrected before protocol registration. It is not a formal observation.

Sources: [Jev pricing](https://docs.typesafe.ai/models.md), [Luna pricing](https://developers.openai.com/api/docs/models/gpt-5.6-luna), [Flash pricing](https://api-docs.deepseek.com/quick_start/pricing), [Flash cache semantics](https://api-docs.deepseek.com/guides/kv_cache).
