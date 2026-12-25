/**
 * Browser-side controller for the local resume builder.
 *
 * @module app
 */

const PANE_TITLES = {
  presets: 'Presets & import',
  match: 'Match posting',
  content: 'Content',
  export: 'Export',
};

let bucket = null;
let activePane = null;
let drag = null;
let currentBucketFingerprint = null;
let loadedJsonFingerprint = null;
let fingerprintWarningText = null;

const $ = id => document.getElementById(id);

const gripHtml =
  '<button type="button" class="grip" aria-label="Reorder: drag, or focus and press up or down arrow" title="Drag, or focus and press up or down arrow">⋮⋮</button>';
const meterHtml = id =>
  `<span class="meter" data-score-for="${id}" hidden><span class="meter-fill"></span></span>`;
const chipsHtml = tags =>
  tags && tags.length
    ? `<div class="chips">${tags.map(t => `<span class="chip">${t}</span>`).join('')}</div>`
    : '';
const rowHead = (cbClass, id, text) => `
  <div class="row-head">
    ${gripHtml}
    <label class="check">
      <input type="checkbox" class="${cbClass}" value="${id}" checked />
      <span class="name">${text}</span>
    </label>
    ${meterHtml(id)}
  </div>`;

function showPane(name) {
  const isOpen = !document.body.classList.contains('panel-collapsed');
  if (isOpen && activePane === name) {
    collapsePanel();
    return;
  }
  activePane = name;
  document.querySelectorAll('.pane').forEach(pane => {
    pane.hidden = pane.dataset.pane !== name;
  });
  $('panelTitle').textContent = PANE_TITLES[name] || '';
  document.querySelectorAll('.rail-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.panel === name);
    btn.setAttribute('aria-pressed', String(btn.dataset.panel === name));
  });
  document.body.classList.remove('panel-collapsed');
  $('panel').inert = false;
}

function collapsePanel() {
  document.body.classList.add('panel-collapsed');
  $('panel').inert = true;
  activePane = null;
  document.querySelectorAll('.rail-btn').forEach(btn => {
    btn.classList.remove('active');
    btn.setAttribute('aria-pressed', 'false');
  });
}

function renderControls() {
  $('presets').innerHTML = '';
  for (const [key, preset] of Object.entries(bucket.presets || {})) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'preset-btn';
    btn.textContent = preset.label || key;
    btn.addEventListener('click', () => applySelection(preset));
    $('presets').appendChild(btn);
  }

  $('summaries').innerHTML = (bucket.summaries || []).map((summary, index) => `
    <label class="choice-card" data-summary-id="${summary.id}">
      <input type="radio" name="summary" value="${summary.id}" ${index === 0 ? 'checked' : ''} />
      <span class="choice-body">
        <span class="choice-title">${summary.id}</span>
        <span class="choice-text">${summary.text}</span>
        ${meterHtml(summary.id)}
      </span>
    </label>
  `).join('');

  $('tree').innerHTML = (bucket.sections || []).map(section => {
    const entries = (bucket.entries || []).filter(entry => entry.section_id === section.id);
    return `
      <article class="card sec-card" data-kind="section" data-id="${section.id}" draggable="true">
        ${rowHead('sec-cb', section.id, section.title)}
        ${entries.map(entry => `
          <div class="entry-block" data-kind="entry" data-id="${entry.id}" draggable="true">
            ${rowHead('entry-cb', entry.id, entry.title)}
            ${chipsHtml(entry.tags)}
            <div class="bullet-list">
              ${(entry.bullets || []).map(bullet => `
                <div class="bullet-item" data-kind="bullet" data-id="${bullet.id}" draggable="true">
                  ${rowHead('bullet-cb', bullet.id, bullet.text)}
                  ${chipsHtml(bullet.tags)}
                </div>
              `).join('')}
            </div>
          </div>
        `).join('')}
      </article>
    `;
  }).join('');
}

function reorderChildrenByIds(container, selector, ids) {
  if (!container || !Array.isArray(ids) || !ids.length) return;
  const rank = new Map(ids.map((id, index) => [id, index]));
  const items = [...container.querySelectorAll(selector)];
  items.sort((left, right) => {
    const leftRank = rank.has(left.dataset.id) ? rank.get(left.dataset.id) : ids.length;
    const rightRank = rank.has(right.dataset.id) ? rank.get(right.dataset.id) : ids.length;
    return leftRank - rightRank;
  });
  items.forEach(item => container.appendChild(item));
}

function applyScoreBadges(debugData) {
  document.querySelectorAll('.meter').forEach(meter => {
    meter.hidden = true;
    meter.classList.remove('hit');
    meter.removeAttribute('title');
    meter.firstElementChild.style.width = '0%';
  });
  if (!debugData) return;

  const maps = [
    debugData.summary_scores || {},
    debugData.section_scores || {},
    debugData.entry_scores || {},
    debugData.bullet_scores || {},
  ];
  const max = Math.max(1, ...maps.flatMap(map => Object.values(map).map(Number)));
  for (const scoreMap of maps) {
    for (const [id, score] of Object.entries(scoreMap)) {
      const meter = document.querySelector(`.meter[data-score-for="${CSS.escape(id)}"]`);
      if (!meter) continue;
      const numericScore = Number(score);
      meter.hidden = false;
      meter.title = `Score ${numericScore}`;
      meter.classList.toggle('hit', numericScore > 0);
      meter.firstElementChild.style.width = `${Math.round((numericScore / max) * 100)}%`;
    }
  }
}

async function refreshBucketFingerprint() {
  const response = await fetch('/api/bucket-fingerprint');
  if (response.ok) {
    const data = await response.json();
    currentBucketFingerprint = data.bucket_fingerprint || null;
  }
  return currentBucketFingerprint;
}

function collectCurrentSelection() {
  const summaryRadio = document.querySelector('input[name="summary"]:checked');
  const company = $('saveCompany').value.trim();
  return {
    summary_id: summaryRadio ? summaryRadio.value : null,
    section_ids: [...document.querySelectorAll('.sec-cb:checked')].map(cb => cb.value),
    entry_ids: [...document.querySelectorAll('.entry-cb:checked')].map(cb => cb.value),
    bullet_ids: [...document.querySelectorAll('.bullet-cb:checked')].map(cb => cb.value),
    company: company || null,
    paper_tint: $('paperTint').checked,
  };
}

async function saveTexAndJson() {
  const status = $('status');
  const filename = $('saveName').value.trim();
  const payload = { ...collectCurrentSelection(), filename, output_name: filename };
  const response = await fetch('/api/save', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    status.className = 'status warn';
    status.textContent = data.detail || 'Save failed';
    return;
  }
  currentBucketFingerprint = data.bucket_fingerprint || currentBucketFingerprint;
  status.className = 'status';
  status.textContent = `Saved: ${data.tex_path} and ${data.json_path}`;
}

function renderStatus() {
  if (!fingerprintWarningText) return;
  const status = $('status');
  status.className = 'status warn';
  status.textContent = fingerprintWarningText;
}

async function syncFingerprintWarning() {
  const latestFingerprint = await refreshBucketFingerprint();
  if (
    loadedJsonFingerprint &&
    latestFingerprint &&
    loadedJsonFingerprint !== latestFingerprint
  ) {
    fingerprintWarningText =
      `Warning: JSON bucket fingerprint (${loadedJsonFingerprint.slice(0, 18)}…) does not match current resume-bucket.yaml (${latestFingerprint.slice(0, 18)}…). ` +
      'Verify IDs and tags.';
  } else {
    fingerprintWarningText = null;
  }
  renderStatus();
}

function applySelection(selection) {
  if (selection.summary_id) {
    const radio = document.querySelector(
      `input[name="summary"][value="${selection.summary_id}"]`
    );
    if (radio) radio.checked = true;
  }
  if (selection.section_ids) {
    const selected = new Set(selection.section_ids);
    document.querySelectorAll('.sec-cb').forEach(cb => (cb.checked = selected.has(cb.value)));
    reorderChildrenByIds($('tree'), '.sec-card', selection.section_ids);
  }
  if (selection.entry_ids) {
    const selected = new Set(selection.entry_ids);
    document.querySelectorAll('.entry-cb').forEach(cb => (cb.checked = selected.has(cb.value)));
    document.querySelectorAll('.sec-card').forEach(section => {
      reorderChildrenByIds(section, '.entry-block', selection.entry_ids);
    });
  }
  if (selection.bullet_ids) {
    const selected = new Set(selection.bullet_ids);
    document.querySelectorAll('.bullet-cb').forEach(cb => (cb.checked = selected.has(cb.value)));
    document.querySelectorAll('.bullet-list').forEach(list => {
      reorderChildrenByIds(list, '.bullet-item', selection.bullet_ids);
    });
  }
  return compilePdf();
}

async function applyJsonPayload() {
  const status = $('status');
  fingerprintWarningText = null;
  let parsed;
  try {
    const cleaned = $('jsonBox').value.trim()
      .replace(/^```(?:json)?/i, '')
      .replace(/```$/, '')
      .trim();
    parsed = JSON.parse(cleaned);
  } catch (error) {
    status.className = 'status warn';
    status.textContent = `Invalid JSON payload: ${error.message}`;
    return;
  }

  loadedJsonFingerprint = parsed.bucket_fingerprint || null;
  const selection = parsed.selection && typeof parsed.selection === 'object'
    ? parsed.selection
    : parsed;
  if (selection.output_name) $('saveName').value = selection.output_name;
  if (typeof selection.paper_tint === 'boolean') $('paperTint').checked = selection.paper_tint;
  $('saveCompany').value = parsed.company ?? selection.company ?? '';
  await applySelection(selection);
  await syncFingerprintWarning();
}

async function matchPosting() {
  const postingText = $('postingBox').value;
  const debug = $('debugMode').checked;
  const response = await fetch(debug ? '/api/match?debug=true' : '/api/match', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ posting_text: postingText }),
  });
  const selection = await response.json();
  const cleanSelection = {
    summary_id: selection.summary_id,
    section_ids: selection.section_ids,
    entry_ids: selection.entry_ids,
    bullet_ids: selection.bullet_ids,
  };
  $('jsonBox').value = JSON.stringify(cleanSelection, null, 2);
  if (selection.debug) {
    $('debugOutput').textContent = JSON.stringify(selection.debug, null, 2);
    $('debugDetails').open = true;
    applyScoreBadges(selection.debug);
  } else {
    applyScoreBadges(null);
  }
  await applySelection(cleanSelection);
}

async function checkGaps() {
  const box = $('gapReport');
  const body = $('gapBody');
  box.hidden = false;
  body.innerHTML = '<p class="muted">Checking posting gaps…</p>';
  const response = await fetch('/api/gaps', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ posting_text: $('postingBox').value }),
  });
  const data = await response.json();
  const format = values => (values && values.length ? values.join(', ') : 'none');
  body.innerHTML = `
    <div class="gap-title">Gap report</div>
    <div class="gap-line"><b>Supported in prose</b>${format(data.supported)}</div>
    <div class="gap-line"><b>Tag-only</b>${format(data.tag_only)}</div>
    <div class="gap-line"><b>Missing</b>${format(data.missing)}</div>
  `;
}

async function compilePdf() {
  const status = $('status');
  status.className = 'status';
  status.textContent = 'Compiling with LuaLaTeX…';
  const { company, ...payload } = collectCurrentSelection();
  const response = await fetch('/api/build', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    status.className = 'status warn';
    status.textContent = data.detail || 'Build failed';
    return;
  }
  $('preview').src = `${data.pdf_url}?t=${Date.now()}`;
  if (data.pages > 1) {
    status.className = 'status warn';
    status.textContent = `Compiled (${data.pages} pages. Trim bullets to fit 1 page.)`;
  } else {
    status.className = 'status';
    status.textContent = `Compiled cleanly (1 page) → ${data.tex_path}`;
  }
  await syncFingerprintWarning();
}

function bindTreeReorder() {
  const tree = $('tree');
  const isSameGroup = (source, target) =>
    Boolean(target) &&
    target !== source &&
    target.dataset.kind === source.dataset.kind &&
    target.parentElement === source.parentElement;
  const clearDropMarks = () =>
    document.querySelectorAll('.drop-before, .drop-after')
      .forEach(element => element.classList.remove('drop-before', 'drop-after'));

  tree.addEventListener('dragstart', event => {
    const item = event.target.closest('[data-kind]');
    if (!item) return;
    drag = item;
    item.classList.add('dragging');
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', item.dataset.id || '');
  });
  tree.addEventListener('dragover', event => {
    if (!drag) return;
    const target = event.target.closest('[data-kind]');
    if (!isSameGroup(drag, target)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
    const rectangle = target.getBoundingClientRect();
    const before = event.clientY < rectangle.top + rectangle.height / 2;
    clearDropMarks();
    target.classList.add(before ? 'drop-before' : 'drop-after');
  });
  tree.addEventListener('drop', event => {
    if (!drag) return;
    const target = event.target.closest('[data-kind]');
    if (!isSameGroup(drag, target)) return;
    event.preventDefault();
    const before = target.classList.contains('drop-before');
    target.parentElement.insertBefore(drag, before ? target : target.nextElementSibling);
    clearDropMarks();
    compilePdf();
  });
  tree.addEventListener('dragend', () => {
    drag?.classList.remove('dragging');
    drag = null;
    clearDropMarks();
  });
  tree.addEventListener('keydown', event => {
    const grip = event.target.closest('.grip');
    if (!grip || !['ArrowUp', 'ArrowDown'].includes(event.key)) return;
    event.preventDefault();
    const item = grip.closest('[data-kind]');
    const direction = event.key === 'ArrowUp' ? -1 : 1;
    const siblings = [...item.parentElement.children]
      .filter(element => element.dataset.kind === item.dataset.kind);
    const target = siblings[siblings.indexOf(item) + direction];
    if (!target) return;
    if (direction < 0) target.before(item);
    else target.after(item);
    grip.focus();
    compilePdf();
  });
}

function bindEvents() {
  document.querySelectorAll('.rail-btn').forEach(button =>
    button.addEventListener('click', () => showPane(button.dataset.panel))
  );
  $('collapseButton').addEventListener('click', collapsePanel);
  $('compileButton').addEventListener('click', compilePdf);
  $('saveButton').addEventListener('click', saveTexAndJson);
  $('applyJsonButton').addEventListener('click', applyJsonPayload);
  $('matchButton').addEventListener('click', matchPosting);
  $('gapButton').addEventListener('click', checkGaps);
  $('gapClose').addEventListener('click', () => { $('gapReport').hidden = true; });
  document.addEventListener('change', event => {
    if (event.target.matches(
      'input[name="summary"], .sec-cb, .entry-cb, .bullet-cb, #paperTint'
    )) {
      compilePdf();
    }
  });
  bindTreeReorder();
}

async function init() {
  const response = await fetch('/api/bucket');
  bucket = await response.json();
  renderControls();
  const firstPreset = Object.keys(bucket.presets || {})[0];
  if (firstPreset) {
    await applySelection(bucket.presets[firstPreset]);
  } else {
    await compilePdf();
  }
}

bindEvents();
showPane('presets');
init();
