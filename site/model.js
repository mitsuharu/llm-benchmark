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
