import collections
import datetime as dt
import hashlib
import json
import math
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent
rows = [json.loads(s) for s in (ROOT/'results.jsonl').read_text().splitlines() if s]
protocol = json.loads((ROOT/'protocol.json').read_text())
dataset = json.loads((ROOT/'dataset.json').read_text())
names = ['jev','luna','flash']
measured = [r for r in rows if r['stage']=='measured']
assert len(measured)==288, f'Incomplete measurement: {len(measured)}/288'
assert len({r['id'] for r in measured})==288
assert hashlib.sha256((ROOT/'dataset.json').read_bytes()).hexdigest()==protocol['dataset_sha256']
assert hashlib.sha256((ROOT/'run.mjs').read_bytes()).hexdigest()==protocol['runner_sha256']
assert hashlib.sha256((ROOT/'generate.py').read_bytes()).hexdigest()==protocol['generator_sha256']

def wilson(k,n):
    z=1.959963984540054
    p=k/n;den=1+z*z/n
    mid=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,mid-half),min(1,mid+half)]

def quantile(xs,p):
    return sorted(xs)[max(0,math.ceil(len(xs)*p)-1)] if xs else None

def distribution(xs):
    return dict(n=len(xs),mean=st.mean(xs),median=st.median(xs),p90=quantile(xs,.90),p95=quantile(xs,.95),min=min(xs),max=max(xs)) if xs else None

def case_type(sample):
    o=json.loads(sample)['current_observation']
    if o['environment']!='production' or o['current_status']=='resolved' or o['affected_customers']==0:
        return 'precedence_override'
    if o['current_security']=='confirmed' or o['current_permanent_data_loss']=='confirmed':
        return 'confirmed_critical'
    return o['current_issue_type']+'_policy'

types={c['id']:case_type(c['sample']) for c in dataset['cases']}
by_provider={n:[r for r in measured if r['provider']==n] for n in names}
for n,rs in by_provider.items():
    assert len(rs)==96 and len({r['case_id'] for r in rs})==96
    assert {r['prefix_sha256'] for r in rs}=={dataset['prefix_sha256']}
for c in dataset['cases']:
    rs=[r for r in measured if r['case_id']==c['id']]
    assert len({r['sample_sha256'] for r in rs})==1
    assert all(r['expected']==c['expected'] for r in rs)

rate_checks=[]
for r in rows:
    if r['provider']!='flash' or not r['success']:
        continue
    when=dt.datetime.fromisoformat(r['started_at'].replace('Z','+00:00'))
    fractional_hour=when.hour+when.minute/60+when.second/3600
    offpeak=when.weekday()>=5 or not (1<=fractional_hour<4 or 6<=fractional_hour<10)
    assert offpeak, f'Flash peak-hours request must be repriced: {r["id"]}'
    rate_checks.append(r['id'])

raw_checks=collections.Counter()
for r in measured:
    raw=json.loads((ROOT/'raw'/f'{r["id"]}.json').read_text())
    if not r['success']:
        continue
    if r['provider']=='flash':
        b=json.loads(raw['raw_response'])
        reasoning=b['choices'][0]['message'].get('reasoning_content')
        assert not reasoning, f'Unexpected Flash reasoning content: {r["id"]}'
        assert raw['request_body']['thinking']=={'type':'disabled'}
        raw_checks['flash_empty_reasoning_content']+=1
    elif r['provider']=='luna':
        assert raw['request_body']['reasoning']=={'effort':'none'}
        assert r['reasoning_tokens']==0
        detail=r['raw_usage']['input_tokens_details']
        assert detail['cache_write_tokens']==0, 'Luna cache writes require surcharge-aware repricing'
        attribution=r['raw_usage']['attribution']
        assert all(item['cached_tokens']==0 for item in attribution['items'].values()), 'Dynamic sample unexpectedly cached'
        assert attribution['request_fields']['instructions']['cached_tokens']==r['cache_hit_tokens']
        raw_checks['luna_explicit_none_and_zero_counter']+=1
        raw_checks['luna_zero_cache_write_counter']+=1
        raw_checks['luna_only_instructions_cached_dynamic_items_uncached']+=1

summary={}
for n,rs in by_provider.items():
    ok=[r for r in rs if r['success']]
    warm=[r for r in ok if r['cache_hit_ratio']>=protocol['warm_cache_threshold']]
    correct=sum(r['correct'] for r in rs)
    grouped={}
    for group in sorted(set(types.values())):
        subset=[r for r in rs if types[r['case_id']]==group]
        grouped[group]={'n':len(subset),'correct':sum(r['correct'] for r in subset)}
    summary[n]={
      'requests':len(rs),'successes':len(ok),'failures':len(rs)-len(ok),
      'correct':correct,'accuracy':correct/len(rs),'accuracy_wilson95':wilson(correct,len(rs)),
      'valid_structured_outputs':sum(bool(r.get('valid')) for r in rs),
      'latency_success_ms':distribution([r['elapsed_ms'] for r in ok]),
      'latency_all_attempts_ms':distribution([r['elapsed_ms'] for r in rs]),
      'public_price_cost_per_success_usd':distribution([r['public_price_cost_usd'] for r in ok]),
      'formal_known_cost_usd':sum(r['public_price_cost_usd'] for r in ok),
      'all_stages_known_cost_usd':sum(r.get('public_price_cost_usd',0) for r in rows if r['provider']==n),
      'unknown_cost_requests':sum(not r['success'] for r in rows if r['provider']==n),
      'tokens':{k:distribution([r[k] for r in ok]) for k in ['input_tokens','cache_hit_tokens','cache_miss_tokens','output_tokens','reasoning_tokens','cache_hit_ratio']},
      'aggregate_cache_hit_ratio':sum(r['cache_hit_tokens'] for r in ok)/sum(r['input_tokens'] for r in ok),
      'verified_warm_requests':len(warm),
      'verified_warm_latency_ms':distribution([r['elapsed_ms'] for r in warm]),
      'verified_warm_mean_cost_usd':st.mean(r['public_price_cost_usd'] for r in warm) if warm else None,
      'models_observed':dict(collections.Counter(r['model'] for r in ok)),
      'by_case_type':grouped,
      'wrong_or_failed_cases':[{k:r.get(k) for k in ['case_id','expected','decision','valid','error','elapsed_ms']} for r in rs if not r['correct']],
      'blocks':{str(b):dict(n=sum(r['block']==b for r in rs),accuracy=st.mean(r['correct'] for r in rs if r['block']==b),
                latency_ms=distribution([r['elapsed_ms'] for r in ok if r['block']==b]),
                cache_hit_ratio=st.mean(r['cache_hit_ratio'] for r in ok if r['block']==b)) for b in range(3)},
      'positions':dict(collections.Counter(i%3 for i,r in enumerate(measured) if r['provider']==n)),
    }

rng=random.Random(20261115)
paired={}
for a,b in [('jev','luna'),('jev','flash'),('luna','flash')]:
    ar={r['case_id']:r for r in by_provider[a] if r['success']}
    br={r['case_id']:r for r in by_provider[b] if r['success']}
    blocks=[[c['id'] for c in dataset['cases'] if c['block']==block and c['id'] in ar and c['id'] in br] for block in range(3)]
    keys=sum(blocks,[])
    bootstrap_diffs=[];bootstrap_ratios=[]
    for _ in range(10000):
        selected=[rng.choice(block) for block in blocks for _ in block]
        am=st.mean(ar[k]['elapsed_ms'] for k in selected);bm=st.mean(br[k]['elapsed_ms'] for k in selected)
        bootstrap_diffs.append(am-bm);bootstrap_ratios.append(am/bm)
    paired[f'{a}_vs_{b}']={
      'paired_cases':len(keys),'a_minus_b_mean_ms':st.mean(ar[k]['elapsed_ms']-br[k]['elapsed_ms'] for k in keys),
      'a_minus_b_mean_ms_bootstrap95':[quantile(bootstrap_diffs,.025),quantile(bootstrap_diffs,.975)],
      'a_over_b_mean_latency':st.mean(ar[k]['elapsed_ms'] for k in keys)/st.mean(br[k]['elapsed_ms'] for k in keys),
      'a_over_b_mean_latency_bootstrap95':[quantile(bootstrap_ratios,.025),quantile(bootstrap_ratios,.975)],
      'a_faster_cases':sum(ar[k]['elapsed_ms']<br[k]['elapsed_ms'] for k in keys),
    }

matched_warm={}
for b in ['luna','flash']:
    ar={r['case_id']:r for r in by_provider['jev'] if r['success']}
    br={r['case_id']:r for r in by_provider[b] if r['success'] and r['cache_hit_ratio']>=protocol['warm_cache_threshold']}
    keys=sorted(ar.keys() & br.keys())
    matched_warm['jev_vs_'+b]={
      'paired_cases':len(keys),
      'jev_mean_ms':st.mean(ar[k]['elapsed_ms'] for k in keys),
      'cached_provider_mean_ms':st.mean(br[k]['elapsed_ms'] for k in keys),
      'jev_over_cached_provider_mean_ms':st.mean(ar[k]['elapsed_ms'] for k in keys)/st.mean(br[k]['elapsed_ms'] for k in keys),
      'jev_mean_cost_usd':st.mean(ar[k]['public_price_cost_usd'] for k in keys),
      'cached_provider_mean_cost_usd':st.mean(br[k]['public_price_cost_usd'] for k in keys),
    }

result={'protocol':protocol,'dataset_manifest':json.loads((ROOT/'dataset-manifest.json').read_text()),
        'measurement_started_at':min(r['started_at'] for r in measured),'measurement_finished_at':max(r['finished_at'] for r in measured),
        'providers':summary,'paired_latency':paired,'matched_verified_warm':matched_warm,'raw_evidence_checks':dict(raw_checks),
        'flash_offpeak_requests_verified':len(rate_checks),
        'protocol_errata':'Flash off-peak pricing verified for every successful request timestamp. The archived original protocol has a Sunday UTC wording error; the actual original run was Monday 04:40-04:45 UTC, also off-peak.'}
luna_rows=by_provider['luna']
assert all('first_text_ms' in r for r in luna_rows if r['success']), 'Missing Luna client first-text timestamps'
result['luna_first_text_timing']={
    'mean_first_text_ms':st.mean(r['first_text_ms'] for r in luna_rows if r['success']),
    'mean_after_first_text_ms':st.mean(r['elapsed_ms']-r['first_text_ms'] for r in luna_rows if r['success']),
    'aggregate_before_first_text_fraction':sum(r['first_text_ms'] for r in luna_rows if r['success'])/sum(r['elapsed_ms'] for r in luna_rows if r['success']),
    'scope':'Client-observed first text, not server prefill-only time. Remaining time is not pure ITL.'}
(ROOT/'summary.json').write_text(json.dumps(result,indent=2)+'\n')

lines=['# Fixed-prefix decision benchmark','',
       'This is a new live measurement, not a reproduction of the September input. Synthetic policy decisions only. '+
       'Jev and Flash use paid public APIs; Luna uses the existing Codex subscription SSE channel. '+
       'The Luna route differs, so these latency results are for the observed channels and do not establish a paid-Luna-API comparison.', '',
       f"Measured {result['measurement_started_at']} through {result['measurement_finished_at']}.", '',
       '## Data and protocol','',
       f"- One identical text prefix: {dataset['prefix_tokens_o200k']:,} o200k tokens, {len(dataset['services'])} meaningful service policies. Same text, not individually resized for each tokenizer.",
       f"- 96 unique cases, 24 each P0/P1/P2/P3; three balanced blocks. Dynamic sample size is recorded in dataset-manifest.json. Independent deterministic labels; no labels in submitted samples.",
       '- Unique namespace at prefix start and unique nonce at dynamic-sample start prevent old-prefix or full-sample reuse. Native choice for Jev, JSON mode for Luna and Flash. Reasoning explicitly disabled where available.',
       '- One request at a time; each case sent to all three, six balanced orders. No retries or selective reruns. Warmups excluded from formal results but retained and included in all-stage costs.',
       '- All formal requests included, regardless of cache hit or correctness. Accuracy counts failed/invalid requests as incorrect. Latency distribution below is for successful completions; failed attempts are reported separately.',
       '- Dataset, generator and runner hashes sealed before full-prefix requests. Wilson accuracy intervals; within-block paired bootstrap (10,000) for latency comparisons. These intervals do not include between-day/provider-route variability.', '',
       '## Formal results','',
       '| Provider | Correct / 96 (Wilson 95%) | Mean ms | Median ms | p90 ms | p95 ms | Cache hit % | Mean noncached tokens | Mean output tokens | Price-equivalent / decision |',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for n in names:
    s=summary[n];l=s['latency_success_ms'];ci=s['accuracy_wilson95'];t=s['tokens']
    lines.append(f"| {n} | {s['correct']}/96 ({100*ci[0]:.1f}–{100*ci[1]:.1f}%) | {l['mean']:.1f} | {l['median']:.1f} | {l['p90']:.1f} | {l['p95']:.1f} | {100*s['aggregate_cache_hit_ratio']:.2f}% | {t['cache_miss_tokens']['mean']:.1f} | {t['output_tokens']['mean']:.1f} | ${s['public_price_cost_per_success_usd']['mean']:.8f} |")
lines += ['', 'Costs use actual per-response cache-hit, cache-miss and output token counters at public prices. '+
          'They are not billing invoices. Luna is an API-list-price equivalent, not a subscription per-request charge. '+
          'Luna explicitly reports cache_write_tokens=0 in all formal requests, so no cache-write surcharge is added for those requests. '+
          'Flash off-peak timing was checked for every successful request. Reasoning tokens are included in output totals, not double-counted.', '',
          '## Paired latency comparisons','',
          '| Pair (A / B) | Paired cases | Mean ratio A/B (95% bootstrap) | Mean difference A−B ms (95% bootstrap) |',
          '|---|---:|---:|---:|']
for pair,p in paired.items():
    rc=p['a_over_b_mean_latency_bootstrap95'];dc=p['a_minus_b_mean_ms_bootstrap95']
    lines.append(f"| {pair} | {p['paired_cases']} | {p['a_over_b_mean_latency']:.3f} ({rc[0]:.3f}–{rc[1]:.3f}) | {p['a_minus_b_mean_ms']:.1f} ({dc[0]:.1f}–{dc[1]:.1f}) |")
lines += ['', '## Matched verified-cache comparison','',
          'Diagnostic subset: cache provider input hit ratio >=85%. Jev is restricted to the exact same case IDs. Main results above retain all requests.', '',
          '| Pair | Matched cases | Jev mean ms | Cached provider mean ms | Jev mean cost | Cached provider mean cost |',
          '|---|---:|---:|---:|---:|---:|']
for pair,p in matched_warm.items():
    lines.append(f"| {pair} | {p['paired_cases']} | {p['jev_mean_ms']:.1f} | {p['cached_provider_mean_ms']:.1f} | ${p['jev_mean_cost_usd']:.8f} | ${p['cached_provider_mean_cost_usd']:.8f} |")
lines += ['', '## Cache behavior, failures and warmup accounting','']
for n in names:
    s=summary[n];wr=[r for r in rows if r['provider']==n and r['stage']=='warmup']
    lines += [f"- {n}: {s['successes']}/96 successful, {s['valid_structured_outputs']}/96 valid structured outputs; {s['verified_warm_requests']}/96 formal requests reached >=85% cached input. Warmups: {len(wr)}; all-stage known price-equivalent ${s['all_stages_known_cost_usd']:.6f}; unknown-cost attempts: {s['unknown_cost_requests']}.",
              '  Warmup hit tokens: '+', '.join(str(r.get('cache_hit_tokens','error')) for r in wr)+'.']
lines += ['', '## Accuracy by task','', '| Task | Jev | Luna | Flash |','|---|---:|---:|---:|']
for t in sorted(set(types.values())):
    entries=[f"{summary[n]['by_case_type'][t]['correct']}/{summary[n]['by_case_type'][t]['n']}" for n in names]
    lines.append('| '+t+' | '+' | '.join(entries)+' |')
lines += ['', '## Per-block stability','', '| Block | Jev mean ms / accuracy | Luna mean ms / accuracy | Flash mean ms / accuracy |','|---|---:|---:|---:|']
for b in range(3):
    entries=[]
    for n in names:
        v=summary[n]['blocks'][str(b)];entries.append(f"{v['latency_ms']['mean']:.1f} / {100*v['accuracy']:.1f}%")
    lines.append(f'| {b+1} | '+' | '.join(entries)+' |')
lines += ['', '## Limits and reproducibility','',
       '- Same semantic input is preserved; tokenizer counts and native wire formats differ. Jev native choice emits probabilities while other providers emit one short JSON object. Output tokens are recorded, not forced artificially equal.',
       '- This is a 96-case synthetic benchmark from one host and one time window, with one request per case/provider. It measures this policy-lookup workload and configured channels; it cannot establish broad model quality or production tail latency.',
       '- Lunar subscription SSE versus direct nonstreaming APIs is a channel/transport confound. Only end-to-end completion time is compared. No claim about comparative time-to-first-token is made.',
       '- Exact rules, examples, thresholds and service catalog remain in prefix.txt/dataset.json. Every formal raw request/response/event and error is retained under raw/. Preliminary transport errors also appear in results.jsonl. Credentials and Authorization headers are never logged.',
       '- Flash does not always expose a reasoning token counter; zero/absent counters were additionally checked against disabled-thinking requests and empty reasoning_content. Luna exposes an explicit zero reasoning counter.',
       '- Luna attribution counters show every dynamic input item has zero cached tokens; all hits are in fixed instructions. Its explicit cache-write counters are zero. Flash reports aggregate hit/miss counters without comparable per-field attribution.',
       '- '+result['protocol_errata'],
       '- The earlier preflight failed because JSON mode requires the word JSON in the input message; this was corrected before protocol registration. It is not a formal observation.', '',
       'Sources: [Jev pricing](https://docs.typesafe.ai/models.md), [Luna pricing](https://developers.openai.com/api/docs/models/gpt-5.6-luna), [Flash pricing](https://api-docs.deepseek.com/quick_start/pricing), [Flash cache semantics](https://api-docs.deepseek.com/guides/kv_cache).', '']
(ROOT/'REPORT.md').write_text('\n'.join(lines))
print(json.dumps({'providers':{n:{k:summary[n][k] for k in ['correct','successes','latency_success_ms','aggregate_cache_hit_ratio','public_price_cost_per_success_usd']} for n in names},'paired_latency':paired},indent=2))
