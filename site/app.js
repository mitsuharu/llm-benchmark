const select = document.querySelector('#version');
const rows = document.querySelector('#rows');
const status = document.querySelector('#status');
const search = document.querySelector('#search');
const modelType = document.querySelector('#type');
const sort = document.querySelector('#sort');
const bars = document.querySelector('#bars');
const overview = document.querySelector('#overview');
const overviewContent = document.querySelector('#overview-content');
const fmt = n => Number.isFinite(n) ? n.toFixed(2) : '—';
const quality = r => r.scored === r.total && r.total > 0 ? r.score : null;
const numberOrder = (a,b) => (Number.isFinite(b)?b:-Infinity)-(Number.isFinite(a)?a:-Infinity);
function renderConditions(cell, run, baseline) {
 const cases = run.case_ids ?? [];
 append(cell, 'p', `このカードの計測対象 ${cases.join('、') || '記録なし'}`);
 const values = conditionValues(run.conditions ?? {}, cases);
 for (const [label, value] of values) {
  if (value != null) append(cell, 'div', `${label} ${value}`);
 }
 if (!baseline) return;
 if (run.retest_reason) {
  append(cell, 'strong', '再計測の目的');
  append(cell, 'p', run.retest_reason);
 }
 const before = new Map(conditionValues(baseline.conditions ?? {}, cases));
 const changes = values.filter(([label, value]) => value != null && before.get(label) !== value);
 if (changes.length) {
  append(cell, 'p', '初回からの設定の違い');
  const list = append(cell, 'ul');
  for (const [label, value] of changes) append(list, 'li', `${label} ${before.get(label) ?? '記録なし'} → ${value}`);
 }
}

function append(parent, tag, text, className) {
 const element = document.createElement(tag);
 if (text != null) element.textContent = text;
 if (className) element.className = className;
 parent.append(element);
 return element;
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

function renderRun(run, label = null, assessment = run.assessment, baseline = null, group = null) {
 const isGroup = group !== null;
 const card = document.createElement('article');
 card.className = 'run-card';
 const main = append(card, 'div', null, 'run-main');
 const identity = append(main, 'div', null, 'run-identity');
 append(identity, 'span', run.model_type, 'model-type').dataset.type = run.model_type;
 if (document.body.classList.contains('picking')) {
  const pick = append(identity, 'label', null, 'pick');
  const checkbox = append(pick, 'input');
  checkbox.type = 'checkbox';
  checkbox.value = run.id;
  checkbox.setAttribute('aria-label', comparisonLabel(run) + ' を比較に選択');
  checkbox.onchange = () => {
   if (checkbox.checked) selected.set(run.id, run);
   else selected.delete(run.id);
   updateSelection();
  };
  pick.append('比較');
  const title = append(identity, 'h3', modelName(run), 'run-name');
  title.title = run.id;
  const settings = run.conditions ?? {};
  const limit = settings.max_tokens?.toLocaleString('ja-JP');
  const spec = append(main, 'div', null, 'run-meta');
  append(spec, 'strong', [run.quantization, runtimeLabel(run)].filter(Boolean).join(' · '));
  const budget = settings.reasoning_budget > 0 ? '予算 ' + settings.reasoning_budget.toLocaleString('ja-JP') : null;
  append(spec, 'div', [label, settings.reasoning_effort, budget, limit && limit + ' tok', run.measured_date].filter(Boolean).join(' · '));
  append(spec, 'div', run.gpu);
  const stats = append(main, 'dl', null, 'metrics');
  for (const [name, text] of [['通常問題の採点', run.scored + ' / ' + run.total + ' 問'],
    ['生成速度（平均）', Number.isFinite(run.speed) ? fmt(run.speed) + ' tok/s' : '—']]) {
   const stat = append(stats, 'div');
   append(stat, 'dt', name);
   append(stat, 'dd', text);
  }
  append(main, 'a', '計測詳細', 'detail-link').href = 'run.html?' + new URLSearchParams({version:run.version,id:run.id});
  return card;
 }
 const title = append(identity, 'h3', modelName(run), 'run-name');
 title.title = run.model;
 if (run.quantization) append(identity, 'p', run.quantization, 'run-quantization');
 const common = field => !isGroup || group.conditions.every(item => item[field] === run[field]);
 const runtime = common('runtime') && common('runtime_version') ? runtimeLabel(run) : null;
 if (runtime) append(identity, 'p', runtime, 'run-meta');
 if (run.gpu && common('gpu')) append(identity, 'p', run.gpu, 'run-meta');
 if (!isGroup) append(identity, 'p', [label, run.measured_at ? `計測 ${assessmentTimeFormat.format(new Date(run.measured_at))} JST` : run.measured_date && `計測日 ${run.measured_date}`,
  `通常問題 ${run.scored} / ${run.total}問採点済み`].filter(Boolean).join(' · '), 'run-note');
 const metrics = append(main, 'dl', null, 'metrics');
 const scoredRun = group?.scoreRun ?? run;
 const score = Number.isFinite(scoredRun.score) && Number.isFinite(scoredRun.scored_points) ?
  `${fmt(scoredRun.score)} / ${scoredRun.scored_points}` : fmt(scoredRun.score);
 const speed = isGroup ? group.speed : run.speed;
 const values = [
  [isGroup ? '通常問題の最高得点' : '通常問題の得点', score],
  [isGroup ? '速度（条件平均）' : '生成速度（平均）', Number.isFinite(speed) ? fmt(speed) + ' tok/s' : '—'],
 ];
 if (!isGroup && Number.isFinite(run.creative)) values.push(['創作問題', fmt(run.creative) + ' / 100']);
 for (const [label, value] of values) {
  const metric = append(metrics, 'div');
  append(metric, 'dt', label);
  append(metric, 'dd', value);
 }
 const assessmentBlock = append(main, 'div', null, 'assessment');
 append(assessmentBlock, 'p', label ? 'この条件の結果' : '全体評価', 'assessment-label');
 if (label) {
  append(assessmentBlock, 'p', formatStatuses(run.status_counts) || '各回の記録なし', 'assessment-summary');
 } else if (assessment) {
  append(assessmentBlock, 'p', assessment.summary, 'assessment-summary');
  appendAssessmentTime(append(assessmentBlock, 'p', null, 'assessment-date'), assessment.assessed_at);
  if (!isGroup) {
   const details = append(assessmentBlock, 'details', null, 'assessment-details');
   append(details, 'summary', '用途・注意点');
   renderAssessmentFields(details, assessment);
  }
 } else append(assessmentBlock, 'p', '評価未登録', 'assessment-date');
 const link = append(main, 'a', isGroup ? '考察・比較' : '計測詳細', 'detail-link');
 const query = new URLSearchParams({version:run.version,id:run.id});
 if (isGroup) query.set('view','group');
 link.href = 'run.html?' + query;
 link.setAttribute('aria-label', run.model + ' の詳細（' + run.id + '）');
 if (isGroup) {
  for (const [i, condition] of group.conditions.entries()) {
   if (!condition.sections?.length) continue;
   append(card, 'strong', i ? `再計測 ${i}` : '初回計測');
   sectionLinks(card, condition);
  }
  return card;
 }
 sectionLinks(card, run);
 const conditions = append(card, 'details', null, 'run-settings');
 const settings = run.conditions ?? {};
 const temperature = Number.isFinite(settings.temperature) ? '温度 ' + localeNumber.format(settings.temperature) : null;
 const budget = settings.enable_thinking_requested === false ? '推論オフ' :
  Number.isFinite(settings.reasoning_budget) ? '推論予算 ' + localeNumber.format(settings.reasoning_budget) :
  settings.reasoning_budget_mode === 'unlimited' ? '推論予算 無制限' : null;
 const cases = run.case_ids ?? [];
 const scope = cases.length === 1 ? cases[0] : cases.length && (cases.length === run.case_count ? `全${cases.length}問` : `一部${cases.length}問`);
 append(conditions, 'summary', [run.baseline_run_id ? '再計測条件' : '計測条件', scope, temperature, budget].filter(Boolean).join(' · '));
 renderConditions(conditions, run, baseline);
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
 for (const {reruns} of groups.values()) sortRetests(reruns);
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

function summarizeGroup({base, reruns}) {
 const conditions = [base, ...reruns];
 const scoreRun = conditions.reduce((best, run) =>
  Number.isFinite(run.score) && (!Number.isFinite(best.score) || run.score > best.score) ? run : best, base);
 const speeds = conditions.map(run => run.speed).filter(Number.isFinite);
 const speed = speeds.length ? speeds.reduce((sum, value) => sum + value, 0) / speeds.length : null;
 const qualityScores = conditions.map(quality).filter(Number.isFinite);
 const qualityScore = qualityScores.length ? Math.max(...qualityScores) : null;
 return {base, reruns, conditions, scoreRun, speed, qualityScore};
}

const selected = new Map();
const pickMode = document.querySelector('#pick-mode');
function setPicking(active) {
 document.body.classList.toggle('picking', active);
 pickMode.setAttribute('aria-pressed', active);
 pickMode.textContent = active ? '比較選択を終了' : '比較するモデルを選択';
}

function updateSelection() {
 const params = new URLSearchParams(location.search);
 params.delete('id');
 const chips = document.querySelector('#chips');
 chips.replaceChildren();
 for (const run of selected.values()) {
  params.append('id', run.id);
  const chip = append(chips, 'button', comparisonLabel(run) + '　×');
  chip.title = run.id;
  chip.setAttribute('aria-label', comparisonLabel(run) + ' を比較から外す');
  chip.onclick = () => { selected.delete(run.id); updateSelection(); };
 }
 const url = new URL(location.href);
 url.search = params;
 if (url.href !== location.href) history.replaceState(null, '', url);
 for (const input of rows.querySelectorAll('.pick input')) {
  input.checked = selected.has(input.value);
  input.disabled = selected.size >= 4 && !input.checked;
 }
 document.querySelector('#selection').hidden = !selected.size;
 document.querySelector('#pick-count').textContent = selected.size + ' / 4 件選択中';
 linkModels3d(document.querySelector('#compare-3d'), [...selected.values()]);
 const link = document.querySelector('#compare-link');
 link.setAttribute('aria-disabled', selected.size < 2);
 if (selected.size < 2) link.removeAttribute('href');
 else link.href = runComparisonHref(select.value, [...selected.keys()]);
}

const expandedGroups = new Set();
fetch('data.json').then(r=>{if(!r.ok)throw Error('data');return r.json()}).then(data=>{
 for(const v of data.versions){const o=document.createElement('option');o.value=v;o.textContent=v === data.default_version ? v+'（既定）' : v;select.append(o)}
 const requested = new URLSearchParams(location.search).get('version');
 select.value = data.versions.includes(requested) ? requested : (data.default_version ?? data.versions[0]);
 for (const run of selectedRuns(data.runs, select.value, new URLSearchParams(location.search))) {
  selected.set(run.id, run);
 }
 setPicking(selected.size > 0);
 pickMode.onclick = () => {
  const active = !document.body.classList.contains('picking');
  if (!active) selected.clear();
  setPicking(active);
  render();
 };
 function render(){
  rows.replaceChildren();bars.replaceChildren();
  const q=search.value.trim().toLowerCase();
  const matches = r => [modelTitle(r),r.model,r.gpu,runtimeLabel(r)].some(v=>String(v??'').toLowerCase().includes(q));
  const picking = document.body.classList.contains('picking');
  const eligible = data.runs.filter(r =>
   r.version === select.value && (!modelType.value || r.model_type === modelType.value));
  if (picking) {
   const labels = new Map();
   for (const {base, reruns} of groupRuns(data.runs.filter(r => r.version === select.value))) {
    if (reruns.length) labels.set(base.id, '初回計測');
    reruns.forEach((run, i) => labels.set(run.id, '再計測 ' + (i + 1)));
   }
   const runs = eligible.filter(matches);
   runs.sort(compareModelAndQuantization);
   status.textContent = runs.length ? runs.length + ' 件の計測' : '該当する測定結果はありません';
   if (sort.value === 'speed') runs.sort((a,b) => numberOrder(a.speed, b.speed));
   if (sort.value === 'score') runs.sort((a,b) => numberOrder(quality(a), quality(b)));
   for (const run of runs) rows.append(renderRun(run, labels.get(run.id)));
   updateSelection();
   return;
  }
  const groups=groupRuns(eligible)
   .filter(({base,reruns})=>matches(base)||reruns.some(matches))
   .map(summarizeGroup);
  groups.sort((a,b)=>sort.value==='speed'?numberOrder(a.speed,b.speed):sort.value==='score'?numberOrder(a.qualityScore,b.qualityScore):compareModelAndQuantization(a.base,b.base));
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
  for(const summary of groups){
   const {base,reruns,conditions} = summary;
   const card=reruns.length ? renderRun(base, null, base.assessment, null, summary) : renderRun(base);
   rows.append(card);
   if(!reruns.length) continue;
   const key=`${base.version}/${base.id}`;
   const group=append(card,'details',null,'group-toggle');
   append(group,'summary',`${reruns.length+1}条件の計測`);
   const note=improvement(base,reruns);
   if(note) append(group,'p',note,'run-note');
   const missingOrder = reruns.some((run, i) => reruns.slice(i+1).some(other =>
    run.measured_date === other.measured_date && !(Number.isInteger(run.verification_order) && Number.isInteger(other.verification_order)) &&
    !(run.measured_at && other.measured_at)));
   if (missingOrder) append(group, 'p', '同じ日の一部の再計測は実施順の記録がありません。', 'run-note');
   const related=append(group,'div',null,'reruns');
   for(const [index, run] of conditions.entries()){
    const child=renderRun(run, index === 0 ? '初回計測' : `再計測 ${index}`, run.assessment, index === 0 ? null : base);
    child.className += ' run-card--child';
    related.append(child);
   }
   group.open=expandedGroups.has(key);
   group.addEventListener('toggle',()=>{
    if(group.open) expandedGroups.add(key);
    else expandedGroups.delete(key);
   });
  }
  updateSelection();
 }
 function renderVersion() {
  const garden = document.querySelector('#garden');
  garden.hidden = !data.runs.some(run => run.version === select.value && run.has_garden);
  garden.href = 'garden.html?' + new URLSearchParams({version:select.value});
  document.querySelector('#models3d').hidden = !data.runs.some(run =>
    run.version === select.value && run.sections?.some(section => section.comparison));
  document.querySelector('#creative').hidden = garden.hidden && document.querySelector('#models3d').hidden;
  renderOverview(data.overviews?.[select.value], data.runs.filter(run => run.version === select.value));
  render();
 }
 select.addEventListener('change', () => {
  selected.clear();
  const url = new URL(location.href);
  url.searchParams.set('version', select.value);
  history.replaceState(null, '', url);
  renderVersion();
 });
 modelType.addEventListener('change', render);
 sort.addEventListener('change',render);search.addEventListener('input',render);renderVersion();
}).catch(()=>{status.textContent='データの読み込みに失敗しました'});
