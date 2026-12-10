function modelName(run) {
  if (run.model_name) return run.model_name;
  const name = run.model.split('/').at(-1);
  const suffix = ':' + run.quantization;
  return run.quantization && name.endsWith(suffix) ? name.slice(0, -suffix.length) : name;
}

function modelTitle(run) {
  return [modelName(run), run.quantization].filter(Boolean).join(' / ');
}

function runtimeLabel(run) {
  const version = run.runtime_version?.trim();
  return [run.runtime, /^\d/.test(version ?? '') ? `v${version}` : version].filter(Boolean).join(' ');
}
