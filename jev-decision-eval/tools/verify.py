import collections
import hashlib
import json
import math
import statistics as st
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/'results/2026-11-15.zip'
EXPECTED_ARCHIVE_SHA256 = 'd9368de58605a59f583de9d59d891996b693ff1ca929dd44bd767dbb7467ef8f'
assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == EXPECTED_ARCHIVE_SHA256

def close(a, b):
    assert math.isclose(a, b, rel_tol=1e-11, abs_tol=1e-9), (a, b)

def same(a, b, where='summary'):
    if isinstance(a, (int, float)) and not isinstance(a, bool):
        close(a, b)
    elif isinstance(a, dict):
        assert a.keys()==b.keys(), where
        for key in a:
            same(a[key], b[key], where+'.'+key)
    elif isinstance(a, list):
        assert len(a)==len(b), where
        for index, (x, y) in enumerate(zip(a, b)):
            same(x, y, where+f'[{index}]')
    else:
        assert a==b, (where, a, b)

with zipfile.ZipFile(ARCHIVE) as archive:
    prefix = 'jev-decision-benchmark-20261115/'
    def read(name):
        return archive.read(prefix+name)
    def obj(name):
        return json.loads(read(name))
    for line in read('SHA256SUMS').decode().splitlines():
        digest, name = line.split('  ', 1)
        assert hashlib.sha256(read(name)).hexdigest() == digest, name
    protocol = obj('protocol.json')
    for field, name in [('dataset_sha256','dataset.json'), ('runner_sha256','run.mjs'), ('generator_sha256','generate.py')]:
        assert hashlib.sha256(read(name)).hexdigest() == protocol[field]
    dataset = obj('dataset.json')
    summary = obj('summary.json')
    for name in ['summary.json','protocol.json','audit.json','dataset-manifest.json','REPORT.md','pricing-snapshot.json']:
        assert (ROOT/'results/2026-11-15'/name).read_bytes() == read(name), name
    rows = [json.loads(line) for line in read('results.jsonl').decode().splitlines()]
    measured = [r for r in rows if r['stage']=='measured']
    assert len(measured)==288 and len({r['id'] for r in measured})==288
    cases = {c['id']:c for c in dataset['cases']}
    assert collections.Counter(c['expected'] for c in cases.values()) == {f'P{i}':24 for i in range(4)}
    catalog = {s['service_id']:s for s in dataset['services']}
    for case in cases.values():
        sample = json.loads(case['sample'])
        o = sample['current_observation']; s = catalog[o['service_id']]
        if o['environment']!='production' or o['current_status']=='resolved' or o['affected_customers']==0:
            expected='P3'
        elif o['current_security']=='confirmed' or o['current_permanent_data_loss']=='confirmed':
            expected='P0'
        elif o['current_issue_type']=='outage':
            expected='P0' if o['affected_customers']>=s['critical_customer_threshold'] and o['duration_minutes']>=s['critical_duration_minutes'] else 'P1'
        elif o['current_issue_type']=='degraded':
            expected='P1' if o['affected_customers']>=s['degraded_customer_threshold'] and o['duration_minutes']>=s['degraded_duration_minutes'] else 'P2'
        else:
            expected='P2' if o['current_issue_type']=='billing' and o['incorrect_charge_confirmed'] else 'P3'
        assert expected==case['expected']
        assert next(iter(sample))=='observation_nonce'
        assert 'expected' not in sample
    for name in ['jev','luna','flash']:
        rs=[r for r in measured if r['provider']==name]
        assert len(rs)==96 and len({r['case_id'] for r in rs})==96
        assert all(r['success'] and r['valid'] for r in rs)
        s=summary['providers'][name]
        assert sum(r['correct'] for r in rs)==s['correct']
        latencies=[r['elapsed_ms'] for r in rs]
        close(st.mean(latencies),s['latency_success_ms']['mean'])
        close(st.median(latencies),s['latency_success_ms']['median'])
        for q in [.90,.95]:
            close(sorted(latencies)[math.ceil(len(rs)*q)-1],s['latency_success_ms'][f'p{int(q*100)}'])
        close(st.mean(r['public_price_cost_usd'] for r in rs),s['public_price_cost_per_success_usd']['mean'])
        for r in rs:
            raw=obj('raw/'+r['id']+'.json')
            case=cases[r['case_id']]
            assert hashlib.sha256(case['sample'].encode()).hexdigest()==r['sample_sha256']
            assert r['input_tokens']==r['cache_hit_tokens']+r['cache_miss_tokens']
            rate=r['public_price_rates_usd_per_million']
            close((r['cache_hit_tokens']*rate['hit']+r['cache_miss_tokens']*rate['miss']+r['output_tokens']*rate['out'])/1e6,r['public_price_cost_usd'])
            if name=='jev':
                assert raw['request_body']['state']==dataset['prefix']+'\nCURRENT SAMPLE (return JSON):\n'+case['sample']
            elif name=='flash':
                assert raw['request_body']['messages']==[{'role':'system','content':dataset['prefix']},{'role':'user','content':'CURRENT SAMPLE (return JSON):\n'+case['sample']}]
                assert raw['request_body']['thinking']=={'type':'disabled'}
                assert not json.loads(raw['raw_response'])['choices'][0]['message'].get('reasoning_content')
            else:
                assert raw['request_body']['instructions']==dataset['prefix']
                usage=raw['raw_usage']
                assert usage['input_tokens_details']['cache_write_tokens']==0
                assert usage['output_tokens_details']['reasoning_tokens']==0
                assert all(x['cached_tokens']==0 for x in usage['attribution']['items'].values())
        print(json.dumps({'provider':name,'n':len(rs),'judgment_errors':96-s['correct'],'format_errors':0,'mean_ms':st.mean(latencies),'cost_per_1000_usd':1000*st.mean(r['public_price_cost_usd'] for r in rs)}))
    luna=[r for r in measured if r['provider']=='luna']
    timing={'mean_first_text_ms':st.mean(r['first_text_ms'] for r in luna),
            'mean_after_first_text_ms':st.mean(r['elapsed_ms']-r['first_text_ms'] for r in luna),
            'aggregate_before_first_text_fraction':sum(r['first_text_ms'] for r in luna)/sum(r['elapsed_ms'] for r in luna)}
    close(timing['mean_first_text_ms'],1309.382271697917)
    close(timing['mean_after_first_text_ms'],309.6820993645839)
    print(json.dumps({'luna_client_first_text_timing':timing}))
    with tempfile.TemporaryDirectory(prefix='jev-benchmark-verify-') as temporary:
        target=Path(temporary)
        for item in archive.infolist():
            relative=Path(item.filename).relative_to(prefix)
            if '..' in relative.parts or relative.is_absolute():
                raise ValueError('Unsafe archive path')
            path=target/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(archive.read(item))
        subprocess.run([sys.executable,str(target/'analyze.py')],check=True,capture_output=True,text=True)
        same(json.loads((target/'summary.json').read_text()), summary)
print('PASS: archive/checksums, sealed inputs, 288 raw requests, labels, costs, TTFT, and full frozen statistical analysis. No API requests.')
