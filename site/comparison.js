// Shared by the result picker and the comparison page.
function comparisonParams(version, ids) {
  const params = new URLSearchParams({version});
  for (const id of ids) params.append('id', id);
  return params;
}

function runComparisonHref(version, ids) {
  if (ids.length < 2 || ids.length > 4) return null;
  return 'compare-runs.html?' + comparisonParams(version, ids);
}

function linkModels3d(link, runs) {
  const ids = runs.filter(r => r.sections.some(s => s.id === 'agent' && s.comparison && s.tested)).map(r => r.id);
  link.hidden = !runs.some(r => r.sections.some(s => s.comparison));
  if (!ids.length) {
    link.href = 'compare.html';
    link.textContent = '選択分の作品なし・3D一覧へ';
    return;
  }
  const params = comparisonParams(runs[0].version, ids);
  params.set('sort', 'selected');
  params.set('only', '1');
  link.href = 'compare.html?' + params;
  link.textContent = ids.length === runs.length ? '3Dで比較 →' : '3Dで比較（' + ids.length + '/' + runs.length + '件）';
}

function selectedRuns(runs, version, params) {
  const byId = new Map(runs.filter(r => r.version === version).map(r => [r.id, r]));
  return [...new Set(params.getAll('id'))].map(id => byId.get(id)).filter(Boolean).slice(0, 4);
}

function comparisonLabel(run) {
  const max = run.conditions?.max_tokens;
  const name = modelName(run);
  return [name, run.quantization && !name.includes(run.quantization) ? run.quantization : null,
    max ? max.toLocaleString('ja-JP') + ' tok' : null, run.baseline_run_id ? '再計測 ' + (run.conditions?.reasoning_effort || run.measured_date || run.verification_order || '') : null]
    .filter(Boolean).join(' · ');
}

function comparisonRows(details, section) {
  const cases = details.map(d => {
    const list = section === 'core' || section === 'html'
      ? d.cases.filter(c => (c.case_id === 'creative-01') === (section === 'html'))
      : d.sections.find(s => s.summary.id === section)?.cases ?? [];
    return new Map(list.map(c => [c.case_id, c]));
  });
  // A partial retest may be first. Start with the most complete problem order.
  const keys = new Set([...cases].sort((a,b) => b.size - a.size).flatMap(m => [...m.keys()]));
  return [...keys].map(id => {
    const cells = cases.map(m => m.get(id));
    const scores = cells.map(c => c?.score).filter(Number.isFinite);
    const max = cells.find(c => Number.isFinite(c?.max_score))?.max_score;
    const common = scores.length === cells.length && Number.isFinite(max) &&
      cells.every(c => c.max_score === max);
    const different = new Set(scores.map(x => x.toFixed(2))).size > 1;
    return {id, cells, max, common, different};
  });
}

function comparisonTotals(rows, size) {
  const common = rows.filter(r => r.common);
  return {
    count: common.length,
    max: common.reduce((sum, r) => sum + r.max, 0),
    scores: Array.from({length:size}, (_, i) =>
      common.reduce((sum, r) => sum + r.cells[i].score, 0)),
  };
}
