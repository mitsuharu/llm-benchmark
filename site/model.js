function modelName(run) {
  if (run.model_name) return run.model_name;
  const name = run.model.split('/').at(-1);
  const suffix = ':' + run.quantization;
  return run.quantization && name.endsWith(suffix) ? name.slice(0, -suffix.length) : name;
}

function modelTitle(run) {
  return [modelName(run), run.quantization].filter(Boolean).join(' / ');
}

const quantizationOrder = new Intl.Collator(undefined, {numeric:true, sensitivity:'base'});

function quantizationLevel(name) {
  const match = name?.match(/(?:^|[-_])I?Q(\d+)(?=$|[-_])/i);
  return match ? Number(match[1]) : Infinity;
}

function compareModelAndQuantization(a, b) {
  const byModel = modelName(a).localeCompare(modelName(b));
  if (byModel) return byModel;
  const aLevel = quantizationLevel(a.quantization);
  const bLevel = quantizationLevel(b.quantization);
  if (aLevel !== bLevel) return aLevel < bLevel ? -1 : 1;
  if (!a.quantization || !b.quantization) return Number(!a.quantization) - Number(!b.quantization);
  return quantizationOrder.compare(a.quantization, b.quantization);
}

function runtimeLabel(run) {
  const version = run.runtime_version?.trim();
  return [run.runtime, /^\d/.test(version ?? '') ? `v${version}` : version].filter(Boolean).join(' ');
}

const localeNumber = new Intl.NumberFormat('ja-JP');

function conditionValues(settings, cases) {
 const num = (value, unit = '') => Number.isFinite(value) ? localeNumber.format(value) + unit : null;
 const thinking = settings.enable_thinking_requested === false || settings.reasoning_effort === 'off' ? 'オフ' :
  settings.reasoning_effort ?? (settings.enable_thinking_requested === true ? 'オン' : null);
 return [
  ['推論', thinking],
  ['推論予算', thinking === 'オフ' ? null : settings.reasoning_budget_mode === 'unlimited' ? '無制限' : num(settings.reasoning_budget, ' tok')],
  ['出力上限', num(settings.max_tokens, ' tok')],
  ['通常問題の制限時間', cases.some(id => id !== 'creative-01') ? num(settings.timeout_seconds, ' 秒') : null],
  ['創作問題の制限時間', cases.includes('creative-01') ? num(settings.creative_timeout_seconds, ' 秒') : null],
  ['温度', num(settings.temperature)],
  ['コンテキスト', num(settings.context_length, ' tok')],
  ['反復ペナルティ', num(settings.repetition_penalty)],
  ['Top-p', num(settings.top_p)],
  ['投機デコード', settings.speculative_decoding],
 ];
}

function sortRetests(reruns) {
  return reruns.sort((a,b) => (a.measured_date ?? '').localeCompare(b.measured_date ?? '') ||
    ((a.verification_order ?? Infinity) - (b.verification_order ?? Infinity)) ||
    ((a.measured_at ? Date.parse(a.measured_at) : Infinity) - (b.measured_at ? Date.parse(b.measured_at) : Infinity)));
}

function formatStatuses(counts) {
  const labels = {completed:'完了', truncated:'打ち切り', timeout:'タイムアウト', error:'エラー'};
  return Object.entries(counts ?? {}).map(([status, count]) => `${labels[status] ?? status} ${count}回`).join(' · ');
}

function sectionLabel(s) {
  if (s.pilot) return s.title + ' · 開発時の試走';
  const result = s.graded ? `${fmt(s.score)} / ${s.maximum}` : s.tested ? '未採点' : '公開結果なし';
  const partial = s.tested && s.graded < s.count ? `（${s.graded}問採点）` : '';
  return `${s.title} · ${result}${partial}`;
}

function sectionLinks(parent, run) {
  if (!run.sections?.length) return;
  const nav = append(parent, 'nav');
  nav.className = 'sections';
  append(nav, 'strong', '別枠評価（通常点には含めません）');
  for (const section of run.sections) {
    const link = append(nav, 'a', sectionLabel(section));
    link.href = 'run.html?' + new URLSearchParams({version:run.version,id:run.id}) + '#' + section.id;
  }
}
