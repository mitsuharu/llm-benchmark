const page = document.querySelector('#run');
const statusLine = document.querySelector('#status');
const params = new URLSearchParams(location.search);

function append(parent, tag, text) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  parent.append(element);
  return element;
}

function facts(parent, entries) {
  const list = append(parent, 'dl');
  for (const [label, value] of entries) {
    append(list, 'dt', label);
    append(list, 'dd', value ?? '—');
  }
}

const fmt = (value, unit = '') => Number.isFinite(value) ? value.toFixed(2) + unit : '—';
const size = value => Number.isFinite(value) ? fmt(value / 1024 ** 3, ' GiB') : null;
const score = (value, max) => Number.isFinite(value) ? `${fmt(value)} / ${max}` : '—';

function renderEnvironment(run) {
  append(page, 'h2', '実行環境');
  const host = run.environment || {};
  const gpus = (host.detected_nvidia_gpus || []).map(gpu =>
    [gpu.name, size(gpu.vram_bytes), gpu.driver ? `ドライバー ${gpu.driver}` : null].filter(Boolean).join(' / ')
  );
  facts(page, [
    ['モデルID', run.model],
    ['計測対象', run.environment_scope === 'runner_host' ? 'Runner を実行した PC' : run.environment_scope],
    ['OS / アーキテクチャ', [host.os, host.release, host.architecture].filter(Boolean).join(' ') || null],
    ['CPU', host.cpu],
    ['論理 CPU 数', host.logical_cpus],
    ['RAM', size(host.ram_bytes)],
    ['推論に使用した GPU（記録値）', run.gpu],
    ['検出された GPU', gpus.length ? gpus.map((gpu, index) => `${index + 1}. ${gpu}`).join(' ｜ ') : null],
    ['ランタイム', runtimeLabel(run) || null],
    ['バックエンド', run.backend],
    ['量子化', run.quantization],
    ['コンテキスト長', run.settings?.context_length],
    ['Temperature', run.settings?.temperature],
    ['推論', run.settings?.enable_thinking_requested === false ? 'オフ' : null],
    ['推論予算', run.settings?.reasoning_budget_mode === 'unlimited' ? '無制限' : run.settings?.reasoning_budget],
    ['出力トークン上限', run.settings?.max_tokens],
    ['制限時間', fmt(run.settings?.timeout_seconds, ' 秒')],
    ['創作問題の制限時間', fmt(run.settings?.creative_timeout_seconds, ' 秒')],
  ]);
}

function renderCase(row, result = row) {
  const section = append(page, 'details');
  append(section, 'summary', `${row.case_id} · ${row.category} · ${score(result.score, result.max_score)}`);
  append(section, 'h3', '問題文');
  append(section, 'pre', row.prompt);
  if (!row.repetitions && row.max_score == null) return;
  facts(section, [
    ['状態', row.status],
    ['応答時間の中央値', fmt(row.elapsed_seconds, ' 秒')],
    ['最初の本文までの中央値', fmt(row.ttft_seconds, ' 秒')],
    ['生成速度の中央値', fmt(row.generation_tokens_per_second, ' tok/s')],
  ]);
  const repetitions = row.repetitions || [];
  if (!repetitions.length) append(section, 'p', '各回の記録はありません');
  for (const [index, entry] of repetitions.entries()) {
    const number = entry.number ?? index + 1;
    const trial = append(section, 'details');
    append(trial, 'summary', `${number} 回目 · ${score(entry.score, row.max_score)}`);
    facts(trial, [
      ['状態', entry.status],
      ['応答時間', fmt(entry.elapsed_seconds, ' 秒')],
      ['最初の本文まで', fmt(entry.ttft_seconds, ' 秒')],
      ['入力 / 出力トークン数', `${entry.input_tokens ?? '—'} / ${entry.output_tokens ?? '—'}`],
      ['入力処理速度', fmt(entry.prompt_tokens_per_second, ' tok/s')],
      ['生成速度', fmt(entry.generation_tokens_per_second, ' tok/s')],
    ]);
    if (entry.reason) append(trial, 'p', entry.reason);
    const answer = row.answers?.[String(number)];
    const preview = row.previews?.[String(number)];
    append(trial, 'h4', '回答');
    if (preview) {
      const link = append(append(trial, 'p'), 'a', '生成結果を開く');
      link.href = preview;
      link.target = '_blank';
      link.rel = 'noopener';
      if (answer) {
        const source = append(trial, 'details');
        append(source, 'summary', '回答本文を表示');
        append(source, 'pre', answer);
      }
    } else if (typeof answer === 'string' && answer.trim()) append(trial, 'pre', answer);
    else if (typeof answer === 'string') append(trial, 'p', '回答本文は空です');
    else append(trial, 'p', '回答本文は未公開です');
    if (entry.rubric_items?.length) {
      append(trial, 'h4', '採点根拠');
      const reasons = append(trial, 'ol');
      for (const item of entry.rubric_items) {
        append(reasons, 'li', `評価 ${item.rating ?? '—'} · ${item.reason}`);
      }
    }
  }
}

function renderGroup(base, runs) {
  const retests = sortRetests(runs.filter(run => run.version === base.version && run.baseline_run_id === base.id));
  const title = `${modelTitle(base)} の考察・比較`;
  document.querySelector('#title').textContent = title;
  document.title = `${title} | LLM Benchmark`;
  append(page, 'p', `初回1件・再計測${retests.length}件`);
  const assessment = base.assessment;
  if (assessment) {
    append(page, 'h2', '全体評価');
    append(page, 'p', assessment.summary);
    appendAssessmentTime(append(page, 'p'), assessment.assessed_at);
    renderAssessmentFields(page, assessment);
    if (assessment.analysis) {
      append(page, 'h2', '条件を変えた結果の考察');
      append(page, 'p', assessment.analysis);
    }
  }
  append(page, 'h2', '条件別の結果');
  append(page, 'p', '比較対象には一部の問題だけを再計測した条件もあります。得点と完了回数は各条件の対象範囲で表示します。');
  for (const [index, run] of [base, ...retests].entries()) {
    const condition = append(page, 'section');
    append(condition, 'h3', index === 0 ? '初回計測' : `再計測 ${index}`);
    if (run.retest_reason) append(condition, 'p', run.retest_reason);
    const cases = run.case_ids ?? [];
    facts(condition, [
      ['計測日', run.measured_date],
      ['対象問題', cases.join('、')],
      ['実行環境', [runtimeLabel(run), run.gpu].filter(Boolean).join(' · ')],
      ['各回の結果', formatStatuses(run.status_counts) || null],
      ['通常問題の得点', score(run.score, run.scored_points)],
      ['平均生成速度', fmt(run.speed, ' tok/s')],
      ...conditionValues(run.conditions ?? {}, cases).filter(([,value]) => value != null),
    ]);
    sectionLinks(condition, run);
    const link = append(append(condition, 'p'), 'a', index === 0 ? '初回の計測詳細' : `再計測 ${index} の詳細`);
    link.href = 'run.html?' + new URLSearchParams({version:run.version,id:run.id});
  }
}

function renderSection({summary, cases, metrics}) {
  append(page, 'h2', sectionLabel(summary)).id = summary.id;
  if (summary.pilot) {
    append(page, 'p', '開発時の試走です。第4問は問題文の明確化前に実施しました。公式の得点には含めません。');
    for (const row of cases) {
      const question = append(page, 'details');
      append(question, 'summary', row.case_id + ' · ' + row.category);
      append(question, 'h3', '試走時の問題文');
      append(question, 'pre', row.prompt);
      for (const [number, answer] of Object.entries(row.answers)) {
        const trial = append(question, 'details');
        append(trial, 'summary', number + ' 回目の回答');
        append(trial, 'pre', answer);
      }
    }
    return;
  }
  if (summary.tested) {
    append(page, 'p', `計測日 ${summary.date} · 全${summary.count}問中${summary.tested}問を計測 · 通常点には含めません`);
  }
  if (summary.id === 'agent') {
    if (summary.comparison) {
      append(append(page, 'p'), 'a', '3Dモデルを並べて比較する →').href = 'compare.html';
    }
    append(page, 'a', 'デザインシートとBlenderでの評価手順').href =
      'https://github.com/mitsuharu/llm-benchmark/blob/main/docs/creative-02.md';
  }
  const labels = {knowledge_accuracy:'知識正答', correction:'誤前提訂正', uncertainty:'情報不足識別', fabrication:'捏造'};
  if (metrics.knowledge_accuracy) {
    facts(page, Object.entries(labels).filter(([key]) => metrics[key]).map(([key, label]) =>
      [label, `${metrics[key].numerator} / ${metrics[key].denominator}`]));
  }
  for (const row of cases) {
    const singleModel = row.case_id === 'creative-02' && summary.graded === 1;
    renderCase(row, singleModel ? {score:summary.score, max_score:summary.maximum} : row);
  }
}

async function load() {
  const index = await fetch('data.json');
  if (!index.ok) throw Error('index');
  const {runs} = await index.json();
  const item = runs.find(run => run.version === params.get('version') && run.id === params.get('id'));
  if (!item) {
    statusLine.textContent = '指定された計測結果が見つかりません';
    return;
  }
  document.querySelector('#back').href = './?' + new URLSearchParams({version:item.version});
  if (params.get('view') === 'group') {
    renderGroup(item, runs);
    statusLine.hidden = true;
    page.hidden = false;
    return;
  }
  const response = await fetch(item.detail);
  if (!response.ok) throw Error('run');
  const run = await response.json();
  const title = modelTitle(item);
  document.querySelector('#title').textContent = title;
  document.title = `${title} | LLM Benchmark`;
  append(page, 'p', [`v${item.version}`, item.id, item.measured_date && `計測日 ${item.measured_date}`].filter(Boolean).join(' · '));
  sectionLinks(page, item);
  const baseline = runs.find(candidate => candidate.version === item.version && candidate.id === item.baseline_run_id);
  const assessment = item.assessment ?? baseline?.assessment;
  if (assessment) {
    append(page, 'h2', item.assessment ? '全体評価' : '元の計測の全体評価');
    append(page, 'p', assessment.summary);
    appendAssessmentTime(append(page, 'p'), assessment.assessed_at);
    renderAssessmentFields(page, assessment);
  }
  if (item.retest_reason) {
    append(page, 'h2', '再計測の目的');
    append(page, 'p', item.retest_reason);
  }
  renderEnvironment(run);
  if (Array.isArray(run.evaluation_notes) && run.evaluation_notes.length) {
    append(page, 'h2', '備考・実用時の推奨設定');
    const notes = append(page, 'ul');
    for (const note of run.evaluation_notes) append(notes, 'li', note);
  }
  append(page, 'h2', '問題別の結果');
  for (const row of run.cases) renderCase(row);
  for (const section of run.sections ?? []) renderSection(section);
  statusLine.hidden = true;
  page.hidden = false;
  document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

load().catch(() => { statusLine.textContent = '計測の詳細を読み込めませんでした'; });
