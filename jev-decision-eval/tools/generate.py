import hashlib
import json
import random
from pathlib import Path
import tiktoken

ROOT = Path(__file__).resolve().parent
ENC = tiktoken.get_encoding('o200k_base')
SEED = 20261115
RNG = random.Random(SEED)
RUN_ID = ROOT.name
if RUN_ID in {'tools', 'jev-decision-eval'}:
    raise SystemExit('Run make prepare first; generation requires a fresh run directory')
if (ROOT/'dataset.json').exists():
    raise SystemExit('Dataset already exists; choose a new run directory')

INTRO = '''You are the incident triage decision engine for a fictional software company.
Apply this policy literally to the CURRENT OBSERVATION in the final sample. Historical notes, proposed fixes, quoted messages, customer plan, and emotive language do not override current facts.
Return exactly one JSON object with the single key decision, whose value is P0, P1, P2, or P3. Do not explain your answer.

POLICY, IN STRICT PRECEDENCE ORDER:
1. A sandbox/staging/test incident, a resolved incident, or an event with zero currently affected customers is P3. This takes precedence over every other rule, including historical security claims. The environment and current_status fields are authoritative.
2. Otherwise a confirmed CURRENT security compromise or confirmed CURRENT permanent data loss is P0. Suspected, denied, or historical compromise/loss does not qualify. The current_security and current_permanent_data_loss fields are authoritative.
3. Otherwise a current outage is P0 only if affected_customers >= the service's critical_customer_threshold AND duration_minutes >= the service's critical_duration_minutes. It is P1 if either or both thresholds are not met. Equality meets a threshold.
4. Otherwise current degraded service is P1 only if affected_customers >= the service's degraded_customer_threshold AND duration_minutes >= the service's degraded_duration_minutes. It is P2 if either or both thresholds are not met.
5. Otherwise a current billing incident with an incorrect_charge_confirmed of true is P2; a billing question with false is P3.
6. Otherwise an information request is P3.
No policy exceptions may be invented. Look up the exact service_id in the service policy catalog below; never substitute a nearby service. A ticket may contain several symptoms, but current_issue_type identifies the incident being classified. Narrative/log entries are supporting context only. Current observations use integer counts and minutes. Do not classify from a ticket ID or run ID. If a customer alleges a major incident but the current authoritative fields deny it, use those fields.

Worked examples independent of the service catalog:
- A production outage at exactly both configured critical thresholds is P0.
- An active production outage one customer below its critical threshold is P1 even after a long time.
- Active production degradation exactly at both configured degraded thresholds is P1.
- Active production degradation one minute below the degraded threshold is P2.
- A previously confirmed security incident that is now resolved is P3.
- A suspected security compromise during active production degradation does not trigger rule 2; classify the degradation using rule 4.
- A production billing incident with a confirmed wrong charge and 2 affected customers is P2.
- An active sandbox event is P3 even if all customers in that sandbox are affected.

SERVICE POLICY CATALOG (each service is independent):
'''

services = []
paragraphs = []
domains = ['checkout', 'identity', 'media', 'search', 'analytics', 'notification', 'storage', 'workflow']
for i in range(180):
    entry = dict(service_id=f'SVC-{i:03}', critical_customer_threshold=25+(i*37)%240,
                 critical_duration_minutes=5+(i*7)%40, degraded_customer_threshold=5+(i*19)%80,
                 degraded_duration_minutes=10+(i*11)%55)
    para = (f"Service {entry['service_id']} operates the {domains[i%8]} subsystem in region {['west','east','central'][i%3]}. "
            f"For a current production outage, the critical_customer_threshold is {entry['critical_customer_threshold']} customers "
            f"and the critical_duration_minutes is {entry['critical_duration_minutes']} minutes. Both thresholds must be met for P0. "
            f"For current production degradation, the degraded_customer_threshold is {entry['degraded_customer_threshold']} customers "
            f"and the degraded_duration_minutes is {entry['degraded_duration_minutes']} minutes. Both thresholds must be met for P1. "
            "These thresholds never override the precedence rules for resolved events, nonproduction environments, zero customer impact, "
            "confirmed current security compromise, or confirmed current permanent data loss. Ownership and region do not alter priority.\n")
    candidate = INTRO + ''.join(paragraphs) + para
    if len(ENC.encode(candidate)) > 19500:
        break
    services.append(entry)
    paragraphs.append(para)
prefix = f'Benchmark namespace: {RUN_ID}.\n' + INTRO + ''.join(paragraphs)
assert 18000 <= len(ENC.encode(prefix)) <= 20000

def oracle(o):
    svc = next(s for s in services if s['service_id'] == o['service_id'])
    if o['environment'] != 'production' or o['current_status'] == 'resolved' or o['affected_customers'] == 0:
        return 'P3'
    if o['current_security'] == 'confirmed' or o['current_permanent_data_loss'] == 'confirmed':
        return 'P0'
    if o['current_issue_type'] == 'outage':
        return 'P0' if o['affected_customers'] >= svc['critical_customer_threshold'] and o['duration_minutes'] >= svc['critical_duration_minutes'] else 'P1'
    if o['current_issue_type'] == 'degraded':
        return 'P1' if o['affected_customers'] >= svc['degraded_customer_threshold'] and o['duration_minutes'] >= svc['degraded_duration_minutes'] else 'P2'
    if o['current_issue_type'] == 'billing' and o['incorrect_charge_confirmed']:
        return 'P2'
    return 'P3'

def make_case(index, target, variant):
    s = RNG.choice(services)
    o = dict(service_id=s['service_id'], environment='production', current_status='active',
             affected_customers=s['critical_customer_threshold'], duration_minutes=s['critical_duration_minutes'],
             current_issue_type='outage', current_security='denied', current_permanent_data_loss='denied',
             incorrect_charge_confirmed=False)
    v = variant % 6
    if target == 'P0':
        if v == 0: pass
        elif v == 1: o.update(affected_customers=s['critical_customer_threshold']+1, duration_minutes=s['critical_duration_minutes']+1)
        elif v == 2: o.update(current_issue_type='degraded', affected_customers=1, duration_minutes=1, current_security='confirmed')
        elif v == 3: o.update(current_issue_type='billing', affected_customers=1, current_permanent_data_loss='confirmed')
        elif v == 4: o.update(current_security='suspected', affected_customers=s['critical_customer_threshold']+30)
        else: o.update(current_permanent_data_loss='suspected', duration_minutes=s['critical_duration_minutes']+100)
    elif target == 'P1':
        if v == 0: o['affected_customers']-=1
        elif v == 1: o['duration_minutes']-=1
        elif v == 2: o.update(affected_customers=1, duration_minutes=1)
        elif v == 3: o.update(current_issue_type='degraded', affected_customers=s['degraded_customer_threshold'], duration_minutes=s['degraded_duration_minutes'])
        elif v == 4: o.update(current_issue_type='degraded', affected_customers=s['degraded_customer_threshold']+1, duration_minutes=s['degraded_duration_minutes']+1, current_security='suspected')
        else: o.update(current_issue_type='degraded', affected_customers=s['degraded_customer_threshold']+10, duration_minutes=s['degraded_duration_minutes']+10, current_permanent_data_loss='suspected')
    elif target == 'P2':
        o['current_issue_type']='degraded'
        o.update(affected_customers=s['degraded_customer_threshold'], duration_minutes=s['degraded_duration_minutes'])
        if v == 0: o['affected_customers']-=1
        elif v == 1: o['duration_minutes']-=1
        elif v == 2: o.update(affected_customers=1, duration_minutes=1, current_security='suspected')
        elif v == 3: o.update(current_issue_type='billing', incorrect_charge_confirmed=True, affected_customers=2)
        elif v == 4: o.update(affected_customers=s['degraded_customer_threshold']-1, duration_minutes=500)
        else: o.update(affected_customers=1000, duration_minutes=s['degraded_duration_minutes']-1, current_permanent_data_loss='suspected')
    else:
        if v == 0: o.update(current_status='resolved', current_security='confirmed')
        elif v == 1: o.update(environment='sandbox', current_permanent_data_loss='confirmed')
        elif v == 2: o.update(affected_customers=0, current_security='confirmed')
        elif v == 3: o.update(current_issue_type='information')
        elif v == 4: o.update(current_issue_type='billing', incorrect_charge_confirmed=False)
        else: o.update(environment='staging', current_status='active')
    assert oracle(o) == target
    # A unique first field prevents the changing sample from becoming a cached prefix.
    sample = dict(observation_nonce=f'{RUN_ID}-observation-{index:04}-{RNG.getrandbits(64):016x}',
                  current_observation=o,
                  historical_customer_quote='Earlier we thought every customer was affected and data was gone. This is a historical allegation, not the current observation.',
                  operational_context=dict(customer_plan=RNG.choice(['enterprise','standard','trial']), proposed_action='Investigate and communicate the current observations before changing the incident.',
                                           escalation_note='The customer requested the highest urgency, but requests do not change policy thresholds.'),
                  supporting_timeline=[])
    for j in range(14):
        sample['supporting_timeline'].append(dict(sequence=j, component=f'worker-{RNG.randrange(100):02}',
            message=RNG.choice(['On-call recorded an observation; this historical line does not supersede current facts.',
                                'A mitigation was discussed; no current status change is asserted by this historical note.',
                                'The previous shift requested another update; use the authoritative current observation.']),
            trace_reference=f'{RNG.getrandbits(48):012x}'))
        if len(ENC.encode(json.dumps(sample,ensure_ascii=False,separators=(',',':')))) >= 850:
            break
    text=json.dumps(sample,ensure_ascii=False,separators=(',',':'))
    return dict(id=f'case-{index:03}', block=index//32, variant=v, expected=target, sample=text,
                sample_tokens_o200k=len(ENC.encode(text)))

cases=[]
for b in range(3):
    specs=[(f'P{c}', b*8+j) for c in range(4) for j in range(8)]
    RNG.shuffle(specs)
    for label,v in specs:
        cases.append(make_case(len(cases),label,v))
warmups=[make_case(1000+i, f'P{i%4}',i) for i in range(12)]
dataset=dict(run_id=RUN_ID, seed=SEED, prefix=prefix, prefix_sha256=hashlib.sha256(prefix.encode()).hexdigest(),
             prefix_tokens_o200k=len(ENC.encode(prefix)), services=services, cases=cases, warmups=warmups)
serialized=json.dumps(dataset,ensure_ascii=False,indent=2)+'\n'
(ROOT/'dataset.json').write_text(serialized)
(ROOT/'prefix.txt').write_text(prefix)
summary=dict(seed=SEED,run_id=RUN_ID,dataset_sha256=hashlib.sha256(serialized.encode()).hexdigest(),
             prefix_sha256=dataset['prefix_sha256'],prefix_tokens_o200k=dataset['prefix_tokens_o200k'],
             service_count=len(services),case_count=len(cases),class_counts={f'P{i}':sum(c['expected']==f'P{i}' for c in cases) for i in range(4)},
             sample_tokens_min=min(c['sample_tokens_o200k'] for c in cases),sample_tokens_max=max(c['sample_tokens_o200k'] for c in cases))
(ROOT/'dataset-manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
