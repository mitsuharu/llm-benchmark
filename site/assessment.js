const assessmentTimeFormat = new Intl.DateTimeFormat('ja-JP', {
  timeZone: 'Asia/Tokyo', dateStyle: 'short', timeStyle: 'short',
});

function appendAssessmentTime(parent, value) {
  const time = document.createElement('time');
  time.dateTime = value;
  time.textContent = `評価 ${assessmentTimeFormat.format(new Date(value))} JST`;
  parent.append(time);
}

function renderAssessmentFields(parent, assessment) {
  for (const [key, label] of [['development', '開発'], ['design', '設計'], ['notes', '特徴・注意点']]) {
    const section = document.createElement('div');
    const title = document.createElement('strong');
    const text = document.createElement('p');
    title.textContent = label;
    text.textContent = assessment[key];
    section.append(title, text);
    parent.append(section);
  }
  if (assessment.recommendations?.length) {
    const section = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = '目的別の推奨パラメータ';
    const list = document.createElement('ul');
    for (const {purpose, settings, evidence} of assessment.recommendations) {
      const item = document.createElement('li');
      const label = document.createElement('strong');
      label.textContent = purpose;
      item.append(label, document.createTextNode(` ${settings}。${evidence}。`));
      list.append(item);
    }
    section.append(title, list);
    parent.append(section);
  }
}
