const $ = selector => document.querySelector(selector);
function add(parent, tag, text = '') {
  const el = document.createElement(tag);
  el.textContent = text;
  parent.append(el);
  return el;
}

function artwork(parent, item, text) {
  const a = add(parent, 'a', text);
  a.href = item.path;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
}

function gallery([data, items]) {
  const params = new URLSearchParams(location.search);
  const requested = params.get('version');
  const version = data.versions.includes(requested) ? requested : data.default_version;
  $('#version').textContent = 'v' + version;
  $('#back').href = 'index.html?' + new URLSearchParams({version});
  const runs = new Map(data.runs.filter(r => r.version === version).map(r => [r.id, r]));
  const groups = new Map();
  for (const item of items) {
    if (item.version !== version || !runs.has(item.id)) continue;
    const run = runs.get(item.id);
    const trial = (item.condition ? '追加試験 ' + item.condition + ' · ' : '') + item.number + '回目';
    if (!groups.has(item.digest)) groups.set(item.digest, []);
    groups.get(item.digest).push({...item, run, trial});
  }

  const search = $('input[type=search]'), type = $('select'), only = $('#only');
  const selected = new Set(params.getAll('work').filter(key => groups.get(key)?.[0].image));
  search.value = params.get('q') || '';
  type.value = params.get('type') || '';
  if (type.selectedIndex < 0) type.selectedIndex = 0;
  only.checked = params.get('only') === '1';
  const cards = [];
  // Show one work per model before the next round of attempts.
  const seen = new Map();
  const works = [];
  for (const [key, entries] of groups) {
    if (!entries[0].image) continue;
    const name = modelName(entries[0].run);
    const round = seen.get(name) || 0;
    seen.set(name, round + 1);
    works.push({key, entries, round});
  }
  works.sort((a, b) => a.round - b.round);
  for (const {key, entries} of works) {
    const item = entries[0];
    const card = add($('#grid'), 'article');
    const row = add(card, 'div');
    row.className = 'row';
    const badge = add(row, 'span');
    badge.className = 'model-type';
    const label = add(row, 'label');
    const box = add(label, 'input');
    box.type = 'checkbox';
    label.append(' 比較');
    box.onchange = () => {
      if (box.checked) selected.add(key);
      else selected.delete(key);
      update();
    };
    const title = add(card, 'h2');
    const meta = add(card, 'p');
    const link = artwork(add(card, 'figure'), item, '');
    const img = add(link, 'img');
    img.loading = 'lazy';
    img.width = 800;
    img.height = 540;
    img.src = item.image;
    if (entries.length > 1) {
      const details = add(card, 'details');
      add(details, 'summary', '同じ作品の計測記録（' + entries.length + '件）');
      for (const e of entries) {
        add(details, 'a', modelName(e.run) + ' · ' + e.run.measured_date + ' · ' + e.trial).href =
          'run.html?' + new URLSearchParams({version,id:e.id});
      }
    }
    const footer = add(card, 'footer');
    const detail = add(footer, 'a', '計測詳細');
    const open = artwork(footer, item, '作品を開く ↗');
    cards.push({card, key, entries, box, badge, title, meta, img, detail, link, open});
  }

  function update() {
    $('#message').textContent = '';
    const url = new URLSearchParams({version});
    if (search.value) url.set('q', search.value);
    if (type.value) url.set('type', type.value);
    if (only.checked) url.set('only','1');
    for (const key of selected) url.append('work', key);
    history.replaceState(null, '', '?' + url);
    const matches = ({run, trial}) => (!type.value || type.value === run.model_type) &&
      [modelTitle(run), run.runtime, trial].join(' ').toLowerCase().includes(search.value.trim().toLowerCase());
    let count = 0;
    for (const c of cards) {
      c.box.checked = selected.has(c.key);
      const entry = c.entries.find(matches);
      c.card.hidden = !entry || (only.checked && !c.box.checked);
      if (c.card.hidden) continue;
      count++;
      const {run, trial, path} = entry;
      c.title.textContent = modelName(run);
      c.badge.dataset.type = c.badge.textContent = run.model_type;
      c.meta.textContent = [run.runtime, run.measured_date, trial].filter(Boolean).join(' · ');
      const name = modelName(run) + ' ' + trial;
      c.box.setAttribute('aria-label', name + ' を比較');
      c.img.alt = name + ' の作品を開く';
      c.link.href = c.open.href = path;
      c.detail.href = 'run.html?' + new URLSearchParams({version,id:run.id});
    }
    $('#count').textContent = count + '作品を表示中　·　' + selected.size + '作品を選択中';
    const other = $('#other');
    other.querySelectorAll('a').forEach(a => a.remove());
    let missing = 0;
    if (!only.checked) for (const entries of groups.values()) {
      const entry = entries.find(matches);
      if (!entry || entry.image) continue;
      artwork(other, entry, modelName(entry.run) + ' · ' + entry.trial + ' ↗');
      missing++;
    }
    other.hidden = !missing;
    other.querySelector('summary').textContent = 'プレビュー画像なし（' + missing + '作品）';
  }
  $('form').onsubmit = e => e.preventDefault();
  $('form').onreset = () => { selected.clear(); queueMicrotask(update); };
  search.oninput = type.onchange = only.onchange = update;
  $('#copy').onclick = async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      $('#message').textContent = 'コピーしました';
    } catch {
      $('#message').textContent = 'アドレスバーのURLをコピーしてください';
    }
  };
  update();
}

Promise.all(['data.json','gardens.json'].map(path => fetch(path).then(r => r.json())))
  .then(gallery).catch(error => {
    console.error(error);
    $('#count').textContent = '作品を読み込めませんでした。';
  });
