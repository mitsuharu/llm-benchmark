const select = document.querySelector('#version');
const rows = document.querySelector('#rows');
const status = document.querySelector('#status');
const search = document.querySelector('#search');
const sort = document.querySelector('#sort');
const bars = document.querySelector('#bars');
const fmt = n => Number.isFinite(n) ? n.toFixed(2) : '—';
const quality = r => r.scored === r.total && r.total > 0 ? r.score : null;
const numberOrder = (a,b) => (Number.isFinite(b)?b:-Infinity)-(Number.isFinite(a)?a:-Infinity);
const localeNumber = new Intl.NumberFormat('ja-JP');

function renderConditions(cell, run) {
 const settings = run.conditions ?? {};
 const cases = run.case_ids ?? [];
 const scope = cases.length === 1 ? cases[0] :
  cases.length === run.case_count ? `全${cases.length}問` :
  cases.length ? `一部 ${cases.length} / ${run.case_count}問` : '—';
 const limit = (value, unit) => Number.isFinite(value) ? localeNumber.format(value) + unit : '—';
 const budget = settings.reasoning_budget_mode === 'unlimited' ? '無制限' : limit(settings.reasoning_budget, ' tok');
 const creativeOnly = cases.length === 1 && cases[0] === 'creative-01';
 const timeout = creativeOnly ? settings.creative_timeout_seconds : settings.timeout_seconds;
 const lines = [scope, `推論予算 ${budget} · 出力上限 ${limit(settings.max_tokens, ' tok')}`,
  `制限時間 ${limit(timeout, ' 秒')}`];
 if (!creativeOnly && cases.includes('creative-01') && Number.isFinite(settings.creative_timeout_seconds)) {
  lines[2] += `（創作 ${limit(settings.creative_timeout_seconds, ' 秒')}）`;
 }
 if (Number.isFinite(settings.temperature) || Number.isFinite(settings.context_length)) {
  lines.push(`Temperature ${limit(settings.temperature, '')} · Context ${limit(settings.context_length, ' tok')}`);
 }
 if (settings.speculative_decoding) lines.push(`投機デコード ${settings.speculative_decoding}`);
 for (const [index, line] of lines.entries()) {
  const item = document.createElement(index === 0 ? 'strong' : 'div');
  item.textContent = line;
  cell.append(item);
 }
}
fetch('data.json').then(r=>{if(!r.ok)throw Error('data');return r.json()}).then(data=>{
 for(const v of data.versions){const o=document.createElement('option');o.value=v;o.textContent=v;select.append(o)}
 function render(){
  rows.replaceChildren();bars.replaceChildren();
  const q=search.value.trim().toLowerCase();
  const runs=data.runs.filter(r=>r.version===select.value && [r.model,r.quantization,r.gpu,r.runtime].some(v=>String(v??'').toLowerCase().includes(q)));
  runs.sort((a,b)=>sort.value==='speed'?numberOrder(a.speed,b.speed):sort.value==='score'?numberOrder(quality(a),quality(b)):a.model.localeCompare(b.model));
  status.textContent=runs.length ? runs.length+' runs' : '該当する測定結果はありません';
  const measured=runs.filter(r=>Number.isFinite(r.speed)&&r.speed>=0);
  const max=Math.max(1,...measured.map(r=>r.speed));
  if(!measured.length)bars.textContent='速度の測定結果はありません';
  for(const r of measured){
   const line=document.createElement('div');line.className='bar';
   const label=document.createElement('span');label.textContent=[r.model,r.gpu,r.quantization,r.id].filter(Boolean).join(' / ');
   const meter=document.createElement('meter');meter.min=0;meter.max=max;meter.value=r.speed;meter.setAttribute('aria-label',label.textContent);
   const value=document.createElement('span');value.textContent=fmt(r.speed)+' tok/s';line.append(label,meter,value);bars.append(line);
  }
  for(const r of runs){
   const tr=document.createElement('tr');
   for(const value of [r.model,r.measured_date,r.quantization,r.gpu,r.runtime]){
    const td=document.createElement('td');td.textContent=value??'—';tr.append(td);
   }
   const conditions=document.createElement('td');
   conditions.className='conditions';
   renderConditions(conditions,r);
   tr.append(conditions);
   for(const value of [r.scored+' / '+r.total,fmt(r.score),fmt(r.creative),fmt(r.speed)]){
    const td=document.createElement('td');td.textContent=value??'—';tr.append(td);
   }
   const link=document.createElement('a');
   link.href='run.html?'+new URLSearchParams({version:r.version,id:r.id});
   link.textContent='詳細';
   link.setAttribute('aria-label',r.model+' の詳細（'+r.id+'）');
   const td=document.createElement('td');td.append(link);tr.append(td);rows.append(tr);
  }
 }
 select.addEventListener('change',render);sort.addEventListener('change',render);search.addEventListener('input',render);render();
}).catch(()=>{status.textContent='データの読み込みに失敗しました'});
