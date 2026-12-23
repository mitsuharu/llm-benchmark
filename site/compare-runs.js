const $ = selector => document.querySelector(selector);
const params = new URLSearchParams(location.search);
const version = params.get('version');
const metrics = {
  score: ['得点', '点'],
  generation_tokens_per_second: ['生成速度', 'tok/s'],
  elapsed_seconds: ['応答時間', '秒'],
  ttft_seconds: ['本文開始まで', '秒'],
};
const sections = {core:'通常問題', maintenance:'保守開発', lean:'Lean', knowledge:'知識', html:'HTML創作'};
const fmt = x => Number.isFinite(x) ? x.toFixed(2) : '—';
const score = c => Number.isFinite(c?.score) ? fmt(c.score) + ' / ' + c.max_score : '—';
const value = (x, unit) => Number.isFinite(x) ? fmt(x) + ' ' + unit : '—';
let metric = Object.hasOwn(metrics, params.get('metric')) ? params.get('metric') : 'score';
let runs, details;
let expanded = params.get('case');
let trial = Number(params.get('trial')) || 1;

function add(parent, tag, text, className) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (className) el.className = className;
  parent.append(el);
  return el;
}

async function load(path) {
  const res = await fetch(path);
  if (!res.ok) throw Error(path);
  return res.json();
}

function updateUrl() {
  const query = comparisonParams(version, runs.map(r => r.id));
  query.set('section', $('#section').value);
  query.set('metric', metric);
  for (const id of ['common','diff']) if ($('#' + id).checked) query.set(id, '1');
  if (expanded) {
    query.set('case', expanded);
    query.set('trial', trial);
  }
  if ($('#environment').getAttribute('aria-expanded') === 'true') query.set('env','1');
  history.replaceState(null, '', '?' + query);
}

function heading(totals) {
  const head = $('thead');
  head.replaceChildren();
  const row = add(head, 'tr');
  const left = add(row, 'th');
  add(left, 'strong', '問題 / モデル');
  add(left, 'small', '共通問題の合計点');
  add(left, 'span', totals.count ? totals.max + ' 点満点' : '—', 'total');
  runs.forEach((r,i) => {
    const th = add(row, 'th');
    add(th, 'span', r.model_type, 'model-type').dataset.type = r.model_type;
    const link = add(th, 'a', modelName(r));
    link.href = 'run.html?' + new URLSearchParams({version, id:r.id});
    const settings = details[i].settings ?? {};
    const limit = settings.max_tokens?.toLocaleString('ja-JP');
    add(th, 'small', [r.runtime, r.quantization && !modelName(r).includes(r.quantization) && r.quantization,
      settings.reasoning_effort, limit && limit + ' tok'].filter(Boolean).join(' · '));
    const section = details[i].sections.find(s => s.summary.id === $('#section').value);
    add(th, 'small', [section?.summary.date ?? r.measured_date, r.baseline_run_id ? '再計測' : null].filter(Boolean).join(' · '));
    add(th, 'span', totals.count ? fmt(totals.scores[i]) + ' / ' + totals.max : '—', 'total');
  });
}

function environment(body) {
  const columns = runs.map((r,i) => {
    const d = details[i];
    const settings = {...r.conditions, ...d.settings};
    if (settings.reasoning_budget === -1) settings.reasoning_budget = '既定（−1）';
    return new Map([
      ['計測 ID', r.id], ['モデル ID', r.model], ['ランタイム', runtimeLabel(r)],
      ['量子化', r.quantization], ['GPU（記録値）', r.gpu], ['バックエンド', d.backend],
      ['対象', r.case_ids.length + ' 問（通常・HTML）'],
      ...conditionValues(settings, r.case_ids),
    ]);
  });
  for (const key of columns[0].keys()) {
    const values = columns.map(c => c.get(key));
    if (values.every(x => x == null)) continue;
    const row = add(body, 'tr', null, 'env');
    add(row, 'td', key);
    for (const v of values) add(row, 'td', v ?? '—');
  }
}

function reasons(cell, entry) {
  if (entry?.reason) add(cell, 'p', entry.reason);
  if (entry?.criteria?.length) add(cell, 'p', '項目別評価　' + entry.criteria.join(' / '));
  const list = add(cell, 'ul');
  for (const item of entry?.rubric_items ?? []) add(list, 'li', (item.rating ?? '—') + ' · ' + item.reason);
  if (entry?.compiled != null) add(list, 'li', entry.compiled ? 'コンパイル成功' : 'コンパイル失敗');
  if (entry?.format_ok != null) add(list, 'li', entry.format_ok ? '形式適合' : '形式不一致');
  for (const test of entry?.tests ?? []) {
    add(list, 'li', (test.name ?? 'テスト') + ' · ' + (test.passed ? '合格' : test.status || '不合格'));
  }
  if (!list.children.length) list.remove();
  if (!cell.childElementCount) add(cell, 'p', '採点根拠の記録なし');
}

function answers(row) {
  const tr = document.createElement('tr');
  tr.className = 'answer';
  const texts = document.createElement('tr');
  texts.className = 'texts';
  add(texts, 'td', '回答本文');
  const side = add(tr, 'td');
  const label = add(side, 'label', '試行');
  const select = add(label, 'select');
  const numbers = new Set();
  for (const c of row.cells) {
    c?.repetitions?.forEach((r,i) => numbers.add(r.number ?? i+1));
    Object.keys(c?.answers ?? {}).forEach(n => numbers.add(Number(n)));
  }
  if (!numbers.size) numbers.add(1);
  for (const n of [...numbers].sort((a,b)=>a-b)) select.add(new Option(n + ' 回目', n));
  if (!numbers.has(trial)) trial = Number(select.value);
  select.value = trial;
  select.onchange = () => {
    trial = Number(select.value);
    texts.remove();
    tr.replaceWith(answers(row));
    $('.answer select').focus({preventScroll:true});
    updateUrl();
  };
  add(side, 'small', '各列で同じ回を表示');
  row.cells.forEach((c,i) => {
    const cell = add(tr, 'td');
    const answer = add(texts, 'td');
    if (!c) { add(cell, 'p', 'この計測では対象外'); return; }
    const entry = c.repetitions?.find((t,j) => (t.number ?? j+1) === trial);
    add(cell, 'strong', modelName(runs[i]));
    const question = add(cell, 'details');
    add(question, 'summary', '問題文');
    add(question, 'pre', c.prompt ?? '問題文なし');
    const status = {completed:'完了', timeout:'時間切れ', truncated:'打ち切り', error:'エラー'};
    add(cell, 'p', ['得点 ' + fmt(entry?.score), status[entry?.status]].filter(Boolean).join(' · '));
    add(cell, 'strong', '採点根拠');
    reasons(add(cell, 'div'), entry);
    const text = c.answers?.[trial];
    add(answer, 'pre', typeof text !== 'string' ? '回答本文の公開記録なし' : text.trim() ? text : '回答本文は空です');
    if (c.previews?.[trial]) {
      const link = add(answer, 'a', 'HTML作品を開く');
      link.href = c.previews[trial];
      link.target = '_blank';
      link.rel = 'noopener';
    }
  });
  const pair = document.createDocumentFragment();
  pair.append(tr, texts);
  return pair;
}

function toggle(row, button) {
  const close = expanded === row.id;
  $('.answer')?.remove();
  $('.texts')?.remove();
  $('tbody button[aria-expanded=true]')?.setAttribute('aria-expanded','false');
  expanded = close ? null : row.id;
  trial = 1;
  if (!close) {
    button.setAttribute('aria-expanded','true');
    const tr = button.closest('tr');
    tr.after(answers(row));
    reveal(tr);
  }
  updateUrl();
}

function reveal(tr) {
  const panel = $('#panel');
  panel.scrollTop += tr.getBoundingClientRect().top - panel.getBoundingClientRect().top - $('thead').offsetHeight - 1;
}

function renderRow(body, row) {
  const tr = add(body, 'tr');
  tr.className = 'problem';
  const title = add(tr, 'td');
  add(title, 'small', row.id);
  const names = {
    'ja-01':'仕様の真偽判定', 'ja-02':'下書きと確定保存', 'swift-01':'非同期検索の競合対策',
    'swift-02':'WebKit の循環参照', 'swift-03':'検索キャッシュの更新',
    'rn-01':'画面間のデータ受け渡し', 'rn-02':'検索 API フック', 'review-01':'Swift コードレビュー',
    'review-02':'React コードレビュー', 'design-01':'GitHub 検索の設計', 'design-02':'画像アップロード',
    'reason-01':'WebView の初期化', 'follow-01':'JSON 出力', 'creative-01':'五重塔と桜',
  };
  const button = add(title, 'button', names[row.id] || row.cells.find(Boolean).category || row.id);
  button.setAttribute('aria-expanded', row.id === expanded);
  tr.onclick = event => {
    if (event.target === button || !window.getSelection().toString()) toggle(row, button);
  };
  const values = row.cells.map(c => c?.[metric]).filter(Number.isFinite);
  const best = (metric === 'elapsed_seconds' || metric === 'ttft_seconds' ? Math.min : Math.max)(...values);
  const limit = metric === 'score' ? row.max : Math.max(...values);
  const winner = values.length > 1 && values.filter(x => fmt(x) === fmt(best)).length === 1;
  row.cells.forEach((c,i) => {
    const v = c?.[metric];
    const cell = add(tr, 'td', null, winner && v === best ? 'best' : '');
    const pilot = details[i].sections.find(s => s.summary.id === $('#section').value)?.summary.pilot;
    add(cell, 'b', metric === 'score' ? score(c) : value(v, metrics[metric][1]));
    if (Number.isFinite(v) && limit > 0) {
      add(add(cell, 'div', null, 'bar'), 'div').style.width = (100*v/limit) + '%';
    }
    const extra = metric === 'score'
      ? value(c?.generation_tokens_per_second,'tok/s') + ' · ' + value(c?.elapsed_seconds,'秒')
      : score(c) + ' 点';
    add(cell, 'small', !c ? '対象外' : pilot ? '試走・採点外' : extra);
    if (c && !Number.isFinite(c.score) && !pilot) {
      const counts = {};
      for (const rep of c.repetitions ?? []) if (rep.status && rep.status !== 'completed') counts[rep.status] = (counts[rep.status] ?? 0)+1;
      add(cell, 'small', formatStatuses(counts) || '採点なし');
    }
  });
  if (expanded === row.id) body.append(answers(row));
}

function render() {
  const current = comparisonRows(details, $('#section').value);
  const totals = comparisonTotals(current, runs.length);
  const shown = current.filter(row => (!$('#common').checked || row.common) && (!$('#diff').checked || row.different));
  if (!shown.some(row => row.id === expanded)) expanded = null;
  $('#info').textContent = '共通採点 ' + totals.count + ' / ' + current.length + ' 問　｜　表示 ' + shown.length +
    ' 問　　合計点は全モデルで採点できた問題だけを集計します。';
  for (const button of $('#metrics').children) button.setAttribute('aria-pressed', button.value === metric);
  heading(totals);
  const body = $('tbody');
  body.replaceChildren();
  if ($('#environment').getAttribute('aria-expanded') === 'true') environment(body);
  for (const row of shown) renderRow(body, row);
  if (!shown.length) add(add(body, 'tr'), 'td', '該当する問題がありません').colSpan = runs.length+1;
  $('#panel').scrollTop = 0;
  if (expanded && !$('.env')) reveal($('.answer').previousElementSibling);
  updateUrl();
}

async function start() {
  const data = await load('data.json');
  runs = selectedRuns(data.runs, version, params);
  if (runs.length < 2) {
    $('#message').textContent = '結果一覧から同じ版の計測を2〜4件選択してください。';
    return;
  }
  details = await Promise.all(runs.map(r => load(r.detail)));
  $('#back').href = './?' + new URLSearchParams({version});
  $('#change').href = './?' + comparisonParams(version, runs.map(r => r.id));
  $('header strong').textContent += '　v' + version;
  $('table').style.setProperty('--n', runs.length);
  $('#models').hidden = !details.some(d => d.sections.some(s => s.summary.comparison));
  for (const [id,name] of Object.entries(sections)) {
    if (comparisonRows(details,id).length) $('#section').add(new Option(name,id));
  }
  if ([...$('#section').options].some(o => o.value === params.get('section'))) $('#section').value = params.get('section');
  $('#section').onchange = () => { expanded = null; render(); };
  for (const [key,[label]] of Object.entries(metrics)) {
    const b = add($('#metrics'), 'button', label);
    b.value = key;
    b.onclick = () => { metric = key; render(); };
  }
  for (const id of ['common','diff']) {
    $('#' + id).checked = params.get(id) === '1';
    $('#' + id).onchange = render;
  }
  const env = $('#environment');
  env.setAttribute('aria-expanded', params.get('env') === '1');
  env.onclick = () => {
    env.setAttribute('aria-expanded', env.getAttribute('aria-expanded') !== 'true');
    render();
  };
  $('#share').onclick = async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      $('#message').textContent = '比較URLをコピーしました。';
    } catch {
      $('#message').textContent = 'アドレスバーのURLをコピーしてください。';
    }
  };
  $('#message').textContent = '';
  $('main').hidden = false;
  render();
}
start().catch(error => {
  console.error(error);
  $('#message').textContent = '計測結果を読み込めませんでした。結果一覧から選び直してください。';
});
