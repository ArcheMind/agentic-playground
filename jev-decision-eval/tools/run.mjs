import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root=path.dirname(fileURLToPath(import.meta.url));
const mode=process.argv[2]??'help';
if(!['preflight','benchmark'].includes(mode)){console.log('Explicit live modes: node run.mjs preflight | benchmark');process.exit(mode==='help'?0:1);}
const data=JSON.parse(fs.readFileSync(path.join(root,'dataset.json'),'utf8'));
const lunaMode='subscription';
if(process.env.BENCHMARK_LUNA_CHANNEL && process.env.BENCHMARK_LUNA_CHANNEL!=='subscription')throw new Error('This reproduction supports only the measured Codex subscription channel');
const names=['jev','luna','flash'];
const logs=path.join(root,'raw');fs.mkdirSync(logs,{recursive:true,mode:0o700});
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const write=(p,x)=>{
  const target=path.join(root,p);
  if(p.startsWith('raw/')&&fs.existsSync(target))fs.renameSync(target,target.replace(/\.json$/,`-retained-${Date.now()}.json`));
  fs.writeFileSync(target,JSON.stringify(x,null,2)+'\n',{mode:0o600});
};
const append=x=>fs.appendFileSync(path.join(root,'results.jsonl'),JSON.stringify(x)+'\n',{mode:0o600});
let lunar;
async function lunarProvider(){
  if(lunar)return lunar;
  const modulePath=process.env.PI_AI_DIR;
  const providerModule=modulePath?pathToFileURL(path.join(modulePath,'providers/openai-codex.js')).href:'@earendil-works/pi-ai/providers/openai-codex';
  const transcriptModule=modulePath?pathToFileURL(path.join(modulePath,'utils/transcript.js')).href:'@earendil-works/pi-ai/utils/transcript';
  const {openaiCodexProvider}=await import(providerModule);
  const {normalizeContext}=await import(transcriptModule);
  const provider=openaiCodexProvider();
  const model=(await provider.getModels()).find(x=>x.id==='gpt-5.6-luna');
  if(!model)throw new Error('Luna absent from installed provider catalog');
  const auth=JSON.parse(fs.readFileSync(process.env.PI_AUTH_FILE??path.join(os.homedir(),'.pi/agent/auth.json'),'utf8'))['openai-codex'];
  if(!auth?.access||auth.expires<Date.now()+300000)throw new Error('Luna subscription credential unavailable or expires in less than five minutes');
  lunar={provider,model,normalizeContext,token:auth.access};return lunar;
}
function bodyFor(name,prefix,sample){
  if(name==='jev')return {model:'jev-1.14.0',state:prefix+'\nCURRENT SAMPLE (return JSON):\n'+sample,
    questions:{decision:{type:'choice',instructions:'Apply the incident triage policy in state to its CURRENT SAMPLE and select the single correct priority.',criteria:{P0:'Priority P0 under the policy.',P1:'Priority P1 under the policy.',P2:'Priority P2 under the policy.',P3:'Priority P3 under the policy.'}}}};
  const messages=[{role:'system',content:prefix},{role:'user',content:'CURRENT SAMPLE (return JSON):\n'+sample}];
  if(name==='flash')return {model:'deepseek-flash',messages,thinking:{type:'disabled'},temperature:0,max_tokens:128,response_format:{type:'json_object'},stream:false};
  throw new Error('Luna uses the subscription provider, not a public API request');
}
async function httpCall(name,body,record){
  if(!['jev','flash'].includes(name))throw new Error('Only Jev and Flash use direct HTTP calls');
  const url=name==='jev'?'https://api.typesafe.ai/v1/systemone':'https://api.deepseek.com/chat/completions';
  const key=process.env[name==='jev'?'TYPESAFE_API_KEY':'DEEPSEEK_API_KEY'];
  if(!key)throw new Error(`Missing credential for ${name}`);
  record.url=url;record.request_body=body;
  if(name==='flash'){
    const when=new Date();const hour=when.getUTCHours()+when.getUTCMinutes()/60;
    const weekday=when.getUTCDay()>=1&&when.getUTCDay()<=5;
    if(weekday&&((hour>=1&&hour<4)||(hour>=6&&hour<10)))throw new Error('This runner uses off-peak Flash prices. Wait for a guaranteed off-peak UTC window.');
  }
  const start=performance.now();
  const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json',Authorization:`Bearer ${key}`},body:JSON.stringify(body),signal:AbortSignal.timeout(60000)});
  record.response_headers_ms=performance.now()-start;
  record.http_status=res.status;
  record.response_headers=Object.fromEntries([...res.headers].filter(([k])=>/^(date|content-type|x-request-id|request-id|openai-processing-ms|cf-ray)$/.test(k)));
  record.raw_response=await res.text();record.network_elapsed_ms=performance.now()-start;
  if(!res.ok)throw new Error(`HTTP ${res.status}: ${record.raw_response.slice(0,2000)}`);
  return JSON.parse(record.raw_response);
}
async function subscriptionCall(prefix,sample,record){
  const {provider,model,normalizeContext,token}=await lunarProvider();
  const events=[];record.raw_events=events;const started=performance.now();
  const context=normalizeContext({systemPrompt:prefix,messages:[{role:'user',content:[{type:'text',text:'CURRENT SAMPLE (return JSON):\n'+sample}],timestamp:0}]});
  const stream=provider.stream(model,context,{apiKey:token,transport:'sse',maxRetries:0,timeoutMs:60000,sessionId:data.run_id,
    maxTokens:128,reasoningEffort:'none',
    onPayload(payload){
      payload.reasoning={effort:'none'};
      payload.text={...payload.text,format:{type:'json_object'}};
      record.request_body=structuredClone(payload);record.url='https://chatgpt.com/backend-api/codex/responses';
      return payload;
    },
    onResponse(res){record.response_headers_ms=performance.now()-started;record.http_status=res.status;record.response_headers=Object.fromEntries(Object.entries(res.headers??{}).filter(([k])=>/^(date|content-type|x-request-id|request-id|openai-processing-ms|cf-ray)$/.test(k)));},
    onProviderStreamEvent(event){events.push(event);}
  });
  let result;
  for await(const e of stream){
    if(e.type==='text_delta'&&record.first_text_ms===undefined)record.first_text_ms=performance.now()-started;
    if(e.type==='done')result=e.message;
    if(e.type==='error')throw new Error(e.error?.errorMessage??JSON.stringify(e.error));
  }
  record.network_elapsed_ms=performance.now()-started;record.raw_events=events;
  if(!result)throw new Error('No completed Luna response');
  record.normalized_response=result;
  const completed=[...events].reverse().find(x=>x.type==='response.completed'||x.type==='response.done');
  const response=completed?.response;
  if(!response?.usage)throw new Error('No raw Luna usage counters in completion event');
  return response;
}
function parseResponse(name,response){
  const usage=response.usage;
  if(!usage)throw new Error('Missing usage counters');
  let decision,output,valid=false,inputTokens,cacheHitTokens,cacheMissTokens,outputTokens,reasoningTokens;
  if(name==='jev'){
    output=response.answers?.decision;decision=output?.choice;
    valid=output?.type==='choice'&&['P0','P1','P2','P3'].includes(decision);
    inputTokens=usage.input_tokens;cacheHitTokens=0;cacheMissTokens=inputTokens;outputTokens=usage.output_tokens;reasoningTokens=0;
  }else{
    if(name==='flash'){
      output=response.choices?.[0]?.message?.content;
      inputTokens=usage.prompt_tokens;cacheHitTokens=usage.prompt_cache_hit_tokens;cacheMissTokens=usage.prompt_cache_miss_tokens;
      outputTokens=usage.completion_tokens;reasoningTokens=usage.completion_tokens_details?.reasoning_tokens??0;
      if(response.choices?.[0]?.message?.reasoning_content)throw new Error('Unexpected Flash reasoning content');
    }else{
      output=(response.output??[]).flatMap(x=>x.content??[]).filter(x=>x.type==='output_text').map(x=>x.text).join('');
      inputTokens=usage.input_tokens;cacheHitTokens=usage.input_tokens_details?.cached_tokens;
      cacheMissTokens=inputTokens-cacheHitTokens;outputTokens=usage.output_tokens;reasoningTokens=usage.output_tokens_details?.reasoning_tokens;
    }
    try{const p=JSON.parse(output);decision=p.decision;valid=Object.keys(p).length===1&&['P0','P1','P2','P3'].includes(decision);}catch{}
  }
  if(![inputTokens,cacheHitTokens,cacheMissTokens,outputTokens,reasoningTokens].every(Number.isFinite))throw new Error('Missing/invalid actual token counters');
  if(inputTokens!==cacheHitTokens+cacheMissTokens)throw new Error('Input token accounting does not reconcile');
  if(reasoningTokens!==0)throw new Error(`Unexpected reasoning tokens: ${reasoningTokens}`);
  return {model:response.model,decision,output,valid,input_tokens:inputTokens,cache_hit_tokens:cacheHitTokens,cache_miss_tokens:cacheMissTokens,output_tokens:outputTokens,reasoning_tokens:reasoningTokens,raw_usage:usage};
}
async function call(name,stage,caseData,index,prefix=data.prefix){
  const id=`${stage}-${String(index).padStart(3,'0')}-${name}`;
  const record={id,provider:name,stage,case_id:caseData.id,block:caseData.block,started_at:new Date().toISOString(),transport:name==='luna'&&lunaMode==='subscription'?'codex-subscription-sse':'direct-api-nonstreaming',
    prefix_sha256:sha(prefix),sample_sha256:sha(caseData.sample),expected:caseData.expected,attempts:1};
  const started=performance.now();
  try{
    const response=name==='luna'&&lunaMode==='subscription'?await subscriptionCall(prefix,caseData.sample,record):await httpCall(name,bodyFor(name,prefix,caseData.sample),record);
    Object.assign(record,parseResponse(name,response));record.success=true;record.correct=record.valid&&record.decision===caseData.expected;
  }catch(e){record.success=false;record.correct=false;record.error={name:e.name,message:e.message,stack:e.stack};}
  record.elapsed_ms=performance.now()-started;record.finished_at=new Date().toISOString();
  if(record.success){
    const rate=name==='jev'?{hit:0,miss:.042,out:0}:name==='luna'?{hit:.02,miss:.2,out:1.2}:{hit:.003,miss:.15,out:.6};
    record.public_price_rates_usd_per_million=rate;
    record.public_price_cost_usd=(record.cache_hit_tokens*rate.hit+record.cache_miss_tokens*rate.miss+record.output_tokens*rate.out)/1e6;
    record.cost_kind=name==='luna'&&lunaMode==='subscription'?'api-list-price-equivalent-not-subscription-billing':'actual-usage-times-public-list-price-not-invoice';
    record.cache_hit_ratio=record.cache_hit_tokens/record.input_tokens;
  }
  write(`raw/${id}.json`,record);
  const compact=Object.fromEntries(Object.entries(record).filter(([k])=>!['request_body','raw_response','raw_events','normalized_response','response_headers'].includes(k)));
  append(compact);
  console.log(JSON.stringify({id,ok:record.success,correct:record.correct,ms:Math.round(record.elapsed_ms),hit:record.cache_hit_tokens,input:record.input_tokens,error:record.error?.message?.slice(0,180)}));
  return record;
}

if(mode==='preflight'){
  const prefix='Classify the supplied sample. Return exactly {"decision":"P0"} as JSON. P0 is the only permitted decision.';
  const checks=[];
  for(const name of names)checks.push(await call(name,'preflight',{id:'transport-only',sample:'Transport validation. Select P0.',expected:'P0'},0,prefix));
  if(checks.some(r=>!r.success||!r.correct))process.exitCode=1;
}else if(mode==='benchmark'){
  const previous=fs.existsSync(path.join(root,'results.jsonl'))?fs.readFileSync(path.join(root,'results.jsonl'),'utf8').trim().split('\n').filter(Boolean).map(JSON.parse):[];
  const preflights=names.map(n=>previous.filter(r=>r.provider===n&&r.stage==='preflight').at(-1));
  if(preflights.some(r=>!r?.success||!r.correct))throw new Error('All transport preflights must pass before the registered experiment');
  if(previous.some(r=>r.stage==='measured'))throw new Error('Measured results already exist; refusing to overwrite or selectively rerun');
  const protocol={version:1,registered_at:new Date().toISOString(),run_id:data.run_id,dataset_sha256:sha(fs.readFileSync(path.join(root,'dataset.json'))),runner_sha256:sha(fs.readFileSync(fileURLToPath(import.meta.url))),generator_sha256:sha(fs.readFileSync(path.join(root,'generate.py'))),
    prefix_sha256:data.prefix_sha256,case_count:96,classes:['P0','P1','P2','P3'],blocks:3,requests_per_case:1,concurrency:1,
    models:{jev:'jev-1.14.0',luna:'gpt-5.6-luna',flash:'deepseek-flash'},luna_channel:lunaMode,
    primary_metrics:['end-to-end completion latency ms: mean median p90 p95','strict valid decision accuracy with Wilson 95% CI','actual cache hit/miss/output/reasoning tokens','public-list-price cost from observed tokens'],
    statistical_protocol:'Wilson 95% intervals for accuracy; nearest-rank p90/p95; paired provider latency differences and ratios bootstrapped 10000 times over case IDs within each 32-case block, seed 20261115. Bootstrap is conditional on this one run and does not capture day/region/channel variation. Report each block separately. No provider exclusion based on accuracy, latency, or hit rates.',
    cache_protocol:'Unique namespace at prefix start; unique observation nonce at sample start. Jev two warmups. Cache providers at least 3 warmups, until 2 consecutive requests >=85% input cache hit or 12 requests. Include every formal request in primary results regardless of cache hit; report verified warm subset separately.',
    warm_cache_threshold:.85,failed_requests:'No retries; failures count as wrong and appear separately. Unknown-cost failures remain unknown.',
    order:'Six Latin/permuted model orders repeated; each case goes to all three before moving on; three blocks of 32 cases with eight cases of each label per block.',
    no_tuning:'Dataset and protocol fixed before first full-prefix request. Warmup predictions do not change prompts, rules, or labels.',
    billing_caveat:'Amounts are usage-counter calculations at public API list prices, not invoices. Codex subscription channel is separate and carries zero claim of per-request API charge. Analysis requires explicit zero Luna cache-write counters; any nonzero value requires surcharge-aware repricing.',
    transport_caveat:'Primary wall time includes each provider native HTTP completion path. Luna subscription necessarily SSE; Jev and Flash nonstreaming. No TTFT/TTFB cross-provider comparison. No CLI/agent overhead.',
    inference_caveat:'Synthetic policy-following dataset only; accuracy does not establish real-world quality. API provider, route, geography, tokenizer, and model-version differences remain confounders.',
    pricing_sources:{jev:'https://docs.typesafe.ai/models.md',luna:'https://developers.openai.com/api/docs/models/gpt-5.6-luna',flash:'https://api-docs.deepseek.com/quick_start/pricing'},
    pricing_retrieved:'2026-11-15',flash_rate_regime:'off-peak; weekday peak UTC windows refused before request; analysis verifies every timestamp'};
  write('protocol.json',protocol);
  for(const name of names){
    let streak=0;
    for(let i=0;i<(name==='jev'?2:12);i++){
      const r=await call(name,'warmup',data.warmups[i],i);
      if(!r.success)throw new Error(`Warmup failure for ${name}; no measured run started`);
      streak=r.cache_hit_ratio>=.85?streak+1:0;
      if(name!=='jev'&&i>=2&&streak>=2)break;
      if(name!=='jev'&&r.cache_hit_ratio<.85)await new Promise(resolve=>setTimeout(resolve,2000));
    }
  }
  const orders=[['jev','luna','flash'],['luna','flash','jev'],['flash','jev','luna'],['flash','luna','jev'],['luna','jev','flash'],['jev','flash','luna']];
  for(let i=0;i<data.cases.length;i++){
    const order=orders[i%orders.length];
    for(let j=0;j<order.length;j++)await call(order[j],'measured',data.cases[i],i);
    if((i+1)%8===0)console.log(JSON.stringify({progress:i+1,total:data.cases.length,at:new Date().toISOString()}));
  }
  console.log('MEASUREMENT_COMPLETE');
}else throw new Error(`Unknown mode ${mode}`);
