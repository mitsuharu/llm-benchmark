const select = document.querySelector('#version');
const rows = document.querySelector('#rows');
const status = document.querySelector('#status');
const search = document.querySelector('#search');
const sort = document.querySelector('#sort');
const bars = document.querySelector('#bars');
const overview = document.querySelector('#overview');
const overviewContent = document.querySelector('#overview-content');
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
 const thinking = settings.enable_thinking_requested === false ? '推論オフ' : `推論予算 ${budget}`;
 const lines = [scope, `${thinking} · 出力上限 ${limit(settings.max_tokens, ' tok')}`,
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

function append(parent, tag, text, className) {
 const element = document.createElement(tag);
 if (text != null) element.textContent = text;
 if (className) element.className = className;
 parent.append(element);
 return element;
}

function modelName(run) {
 if (run.model_name) return run.model_name;
 const name = run.model.split('/').at(-1);
 const suffix = ':' + run.quantization;
 return run.quantization && name.endsWith(suffix) ? name.slice(0, -suffix.length) : name;
}

function renderOverview(assessment, runs) {
 overview.hidden = !assessment;
 overviewContent.replaceChildren();
 if (!assessment) return;
 const meta = append(overviewContent, 'p', `全${assessment.reviewed_runs}件の計測・再計測 · `, 'overview-meta');
 appendAssessmentTime(meta, assessment.assessed_at);
 const byId = new Map(runs.map(run => [run.id, run]));
 for (const section of assessment.sections) {
  append(overviewContent, 'h3', section.label, 'overview-heading');
  const group = append(overviewContent, 'div', null, 'overview-grid');
  for (const item of section.items) {
   const card = append(group, 'article', null, 'overview-entry');
   append(card, 'h4', item.title);
   append(card, 'p', item.text);
   const sources = append(card, 'p', null, 'overview-sources');
   for (const [index, id] of item.run_ids.entries()) {
    const run = byId.get(id);
    if (!run) continue;
    const link = append(sources, 'a', item.run_ids.length === 1 ? '計測の根拠' : `計測の根拠 ${index + 1}`);
    link.href = 'run.html?' + new URLSearchParams({version:run.version,id});
    link.setAttribute('aria-label', `${link.textContent} · ${item.title} · ${id}`);
   }
  }
 }
 append(overviewContent, 'p', assessment.notes, 'overview-meta');
}

function renderRun(run, isOriginal = false, assessment = run.assessment) {
 const card = document.createElement('article');
 card.className = 'run-card';
 const main = append(card, 'div', null, 'run-main');
 const identity = append(main, 'div', null, 'run-identity');
 const title = append(identity, 'h3', run.model_title ?? modelName(run), 'run-name');
 title.title = run.model;
 const runtime = [run.quantization, run.runtime].filter(Boolean).join(' / ');
 if (runtime) append(identity, 'p', runtime, 'run-meta');
 if (run.gpu) append(identity, 'p', run.gpu, 'run-meta');
 append(identity, 'p', [isOriginal && '元の計測', run.measured_date && `計測日 ${run.measured_date}`,
  `通常問題 ${run.scored} / ${run.total}問採点済み`].filter(Boolean).join(' · '), 'run-note');
 const metrics = append(main, 'dl', null, 'metrics');
 const score = Number.isFinite(run.score) && Number.isFinite(run.scored_points) ?
  `${fmt(run.score)} / ${run.scored_points}` : fmt(run.score);
 const values = [
  ['通常問題の得点', score],
  ['生成速度（平均）', Number.isFinite(run.speed) ? fmt(run.speed) + ' tok/s' : '—'],
 ];
 if (Number.isFinite(run.creative)) values.push(['創作問題', fmt(run.creative) + ' / 100']);
 for (const [label, value] of values) {
  const metric = append(metrics, 'div');
  append(metric, 'dt', label);
  append(metric, 'dd', value);
 }
 const assessmentBlock = append(main, 'div', null, 'assessment');
 append(assessmentBlock, 'p', '全体評価', 'assessment-label');
 if (assessment) {
  append(assessmentBlock, 'p', assessment.summary, 'assessment-summary');
  appendAssessmentTime(append(assessmentBlock, 'p', null, 'assessment-date'), assessment.assessed_at);
  const details = append(assessmentBlock, 'details', null, 'assessment-details');
  append(details, 'summary', '用途・注意点');
  renderAssessmentFields(details, assessment);
 } else append(assessmentBlock, 'p', '評価未登録', 'assessment-date');
 const link = append(main, 'a', '詳細', 'detail-link');
 link.href = 'run.html?' + new URLSearchParams({version:run.version,id:run.id});
 link.setAttribute('aria-label', run.model + ' の詳細（' + run.id + '）');
 const conditions = append(card, 'details', null, 'run-settings');
 const settings = run.conditions ?? {};
 const temperature = Number.isFinite(settings.temperature) ? '温度 ' + localeNumber.format(settings.temperature) : null;
 const budget = settings.enable_thinking_requested === false ? '推論オフ' :
  Number.isFinite(settings.reasoning_budget) ? '推論予算 ' + localeNumber.format(settings.reasoning_budget) :
  settings.reasoning_budget_mode === 'unlimited' ? '推論予算 無制限' : null;
 const cases = run.case_ids ?? [];
 const scope = cases.length === 1 ? cases[0] : cases.length && (cases.length === run.case_count ? `全${cases.length}問` : `一部${cases.length}問`);
 append(conditions, 'summary', ['計測条件', scope, temperature, budget].filter(Boolean).join(' · '));
 renderConditions(conditions, run);
 return card;
}

function groupRuns(runs) {
 const groups = new Map(runs.map(run => [run.id, {base:run, reruns:[]}]));
 for (const run of runs) {
  const parent = groups.get(run.baseline_run_id);
  if (parent && parent.base !== run && !parent.base.baseline_run_id) {
   parent.reruns.push(run);
   groups.delete(run.id);
  }
 }
 return [...groups.values()];
}

function improvement(base, reruns) {
 for (const rerun of reruns) {
  for (const [id, before] of Object.entries(base.case_outcomes ?? {})) {
   const after = rerun.case_outcomes?.[id];
   if (before.repeat > 0 && before.empty === before.repeat && after?.repeat > 0 &&
       after.completed === after.repeat && after.answered === after.repeat) {
    return `${id}：本文なし ${before.repeat}/${before.repeat} → 完了 ${after.completed}/${after.repeat}`;
   }
  }
 }
 return null;
}

function bestScore(base, reruns) {
 return reruns.reduce((best, run) =>
  Number.isFinite(run.score) && (!Number.isFinite(best.score) || run.score > best.score) ? run : best, base);
}

const expandedGroups = new Set();
fetch('data.json').then(r=>{if(!r.ok)throw Error('data');return r.json()}).then(data=>{
 for(const v of data.versions){const o=document.createElement('option');o.value=v;o.textContent=v;select.append(o)}
 function render(){
  rows.replaceChildren();bars.replaceChildren();
  const q=search.value.trim().toLowerCase();
  const matches = r => [modelName(r),r.model_title,r.model,r.quantization,r.gpu,r.runtime].some(v=>String(v??'').toLowerCase().includes(q));
  const groups=groupRuns(data.runs.filter(r=>r.version===select.value))
   .filter(({base,reruns})=>matches(base)||reruns.some(matches))
   .map(group=>({...group, representative:bestScore(group.base,group.reruns)}));
  const compare=(a,b)=>sort.value==='speed'?numberOrder(a.speed,b.speed):sort.value==='score'?numberOrder(quality(a),quality(b)):modelName(a).localeCompare(modelName(b));
  groups.sort((a,b)=>compare(a.representative,b.representative));
  const runs=groups.flatMap(({base,reruns})=>[base,...reruns]);
  status.textContent=runs.length ? `${groups.length} グループ（${runs.length} 件の計測）` : '該当する測定結果はありません';
  const measured=runs.filter(r=>Number.isFinite(r.speed)&&r.speed>=0);
  const max=Math.max(1,...measured.map(r=>r.speed));
  if(!measured.length)bars.textContent='速度の測定結果はありません';
  for(const r of measured){
   const line=document.createElement('div');line.className='bar';
   const label=document.createElement('span');label.className='bar-label';
   label.textContent=[modelName(r),r.quantization,r.gpu,r.id].filter(Boolean).join(' · ');
   const meter=document.createElement('meter');meter.min=0;meter.max=max;meter.value=r.speed;meter.setAttribute('aria-label',label.textContent);
   const value=document.createElement('span');value.textContent=fmt(r.speed)+' tok/s';line.append(label,meter,value);bars.append(line);
  }
  for(const {base,reruns,representative} of groups){
   const card=renderRun(representative, false, representative.assessment ?? base.assessment);
   rows.append(card);
   if(!reruns.length) continue;
   const key=`${base.version}/${base.id}`;
   const group=append(card,'details',null,'group-toggle');
   append(group,'summary',`${reruns.length+1}条件の計測`);
   const note=improvement(base,reruns);
   if(note) append(group,'p',note,'run-note');
   const related=append(group,'div',null,'reruns');
   for(const run of [base,...reruns]){
    if(run===representative) continue;
    const child=renderRun(run, run===base);
    child.className += ' run-card--child';
    related.append(child);
   }
   group.open=expandedGroups.has(key);
   group.addEventListener('toggle',()=>{
    if(group.open) expandedGroups.add(key);
    else expandedGroups.delete(key);
   });
  }
 }
 function renderVersion() {
  renderOverview(data.overviews?.[select.value], data.runs.filter(run => run.version === select.value));
  render();
 }
 select.addEventListener('change',renderVersion);sort.addEventListener('change',render);search.addEventListener('input',render);renderVersion();
}).catch(()=>{status.textContent='データの読み込みに失敗しました'});
