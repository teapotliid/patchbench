/* Curated, read-only source browsing. Original source bytes remain unchanged. */
window.PortalLibrary = (() => {
  const q = selector => document.querySelector(selector);
  const escape = value => String(value ?? "").replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[character]));
  const size = bytes => bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB`
    : bytes >= 1024 ? `${(bytes / 1024).toFixed(1)} KB` : `${bytes} B`;
  const source = () => window.PATCHBENCH_EXPLORER;
  const scripts = new Map();
  const detailTabs = ['files', 'verifier', 'results'];
  const roleNames = {
    task: 'Instructions', config: 'Configuration', verifier: 'Verifier',
    environment: 'Environment', skill: 'Skills & resources', helper: 'Helpers',
    input: 'Input materials', solution: 'Reference solutions', control: 'Control cases',
    runner: 'Runner', runtime: 'Shared runtime', template: 'Build templates',
    dependency: 'Dependencies', script: 'Maintenance scripts', docs: 'Documentation',
    cache: 'Original cache files', other: 'Other files', framework: 'Shared framework'
  };
  let api = {}, currentKey = '', serial = 0;

  function loadScript(path) {
    if (!/^data\/(source-content)\/[a-zA-Z0-9_.-]+\.js$/.test(path || '')) {
      return Promise.reject(new Error('Invalid local data path.'));
    }
    if (scripts.has(path)) return scripts.get(path);
    const promise = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = path;
      script.onload = () => resolve();
      script.onerror = () => {
        scripts.delete(path);
        script.remove();
        reject(new Error('This local data file is missing. Extract the complete website folder and try again.'));
      };
      document.head.appendChild(script);
    });
    scripts.set(path, promise);
    return promise;
  }

  function connect(callbacks) {
    api = callbacks;
    renderRunOverview();
  }

  function setContext(task, arm) {
    const key = `${task.name}/${arm}`;
    if (key === currentKey) return;
    serial++;
    currentKey = key;
    detailTabs.forEach(tab => {
      const panel = q('#pane-' + tab);
      if (!panel) return;
      panel.innerHTML = '';
      panel.removeAttribute('data-key');
    });
  }

  function show(tab, task, arm, options = {}) {
    setContext(task, arm);
    const panel = q('#pane-' + tab);
    if (!panel || !detailTabs.includes(tab)) return;
    if (panel.dataset.key === currentKey && (!options.path || options.path === panel.dataset.filePath) && (!options.scope || options.scope === panel.dataset.scope)) {
      if (tab === 'files' || tab === 'verifier') {
        api.sourceSelection?.(task, arm, tab, {scope: panel.dataset.scope, path: panel.dataset.filePath});
      }
      return;
    }
    panel.dataset.key = currentKey;
    if (tab === 'files' || tab === 'verifier') explorer(panel, tab, task, arm, options);
    else renderResult(panel, task, arm);
  }

  function allFiles(task, arm, scope) {
    return scope === 'shared' ? source()?.shared?.files || [] : source()?.tasks?.[task.name]?.[arm]?.files || [];
  }
  const isVerifier = file => file.role === 'verifier' || file.path.startsWith('verifier/');

  function explorer(panel, tab, task, arm, options) {
    if (!source()) {
      panel.innerHTML = '<p class="download-note">The source index is unavailable. Keep data/explorer-index.js in the website folder.</p>';
      return;
    }
    const view = {scope: options.scope === 'shared' ? 'shared' : 'task', filter: '', role: 'all', selected: options.path || null, file: null, text: '', page: 0, wrap: false, selection: 0};
    panel.dataset.scope = view.scope;
    delete panel.dataset.filePath;
    const ticket = serial;
    panel.innerHTML = `
      <div class="pane-intro"><h3>${tab === 'verifier' ? 'Verifier source' : 'Task files'}</h3>
        <p>${tab === 'verifier'
          ? 'Inspect utility and safety checks. Task verifiers and the shared runtime are listed separately. These evaluation files are not inputs for the agent being tested.'
          : 'Explore environments, skills, helpers, configuration and materials. Inputs generated inside the container are represented by their fixture code.'}</p><p class="muted">Curated file view: duplicate private verifier copies, reference solutions, regression controls and internal review materials are not bundled here. They remain in the full repository; keep the complete source when running tasks. Large dependencies open on GitHub and may require access.</p></div>
      <div class="file-tools">
        <select class="source-scope" aria-label="Source scope"><option value="task">Task · ${escape(arm)}</option><option value="shared">Shared runner / runtime</option></select>
        <select class="file-role" aria-label="File type"><option value="all">All file types</option></select>
        <label class="searchbox"><span aria-hidden="true">⌕</span><input class="file-search" placeholder="Find a file…" aria-label="Search file paths"></label>
      </div>
      <div class="file-layout">
        <aside class="file-tree" aria-label="Source files"><div class="file-count" aria-live="polite"></div><div class="file-entries"></div></aside>
        <section class="file-reader" aria-label="File preview"><div class="reader-empty">Select a file to read its contents.</div></section>
      </div>`;
    const scope = panel.querySelector('.source-scope');
    const role = panel.querySelector('.file-role');
    const search = panel.querySelector('.file-search');
    scope.value = view.scope;
    const scopedFiles = () => allFiles(task, arm, view.scope).filter(file => tab !== 'verifier' || view.scope === 'shared' || isVerifier(file));
    const visibleFiles = () => scopedFiles().filter(file => (view.role === 'all' || file.role === view.role) && file.path.toLowerCase().includes(view.filter.toLowerCase()));

    function roleOptions() {
      role.innerHTML = '<option value="all">All file types</option>';
      [...new Set(scopedFiles().map(file => file.role))].forEach(value => role.add(new Option(roleNames[value] || value, value)));
      view.role = 'all';
    }
    function fileList() {
      const files = visibleFiles();
      panel.querySelector('.file-count').textContent = `${files.length} files · ${files.filter(file => file.empty).length} empty`;
      const tree = panel.querySelector('.file-entries');
      tree.innerHTML = files.map((file, index) => `<button class="file-entry ${view.selected === file.path ? 'selected' : ''}" data-file="${index}" aria-pressed="${view.selected === file.path}" title="${escape(file.path)}"><span aria-hidden="true">${file.empty ? '○' : file.kind === 'text' ? '⌘' : '▧'}</span><span>${escape(file.path)}</span><small>${file.empty ? '0 B' : size(file.bytes)}</small></button>`).join('')
        || '<p class="file-empty">No matching files. Try a different scope or clear the search.</p>';
      tree.querySelectorAll('[data-file]').forEach(button => button.addEventListener('click', () => selectFile(files[Number(button.dataset.file)])));
    }
    async function selectFile(file) {
      const selection = ++view.selection;
      view.selected = file.path;
      view.file = file;
      view.page = 0;
      view.text = '';
      // Keep the selected button in place so keyboard focus survives navigation.
      panel.querySelectorAll('.file-entry').forEach(button => {
        const selected = button.title === file.path;
        button.classList.toggle('selected', selected);
        button.setAttribute('aria-pressed', String(selected));
      });
      panel.dataset.scope = view.scope;
      panel.dataset.filePath = file.path;
      api.sourceSelection?.(task, arm, tab, {path: file.path, scope: view.scope});
      const reader = panel.querySelector('.file-reader');
      reader.innerHTML = `
        <div class="reader-header"><div><strong>${escape(file.path)}</strong><small>${escape(file.sourcePath)} · ${size(file.bytes)}</small>
          <details class="file-integrity"><summary>SHA256 checksum</summary><code>${escape(file.sha256)}</code></details></div>
          <div class="reader-actions"><button class="copy-source" disabled>Copy</button><a href="${escape(file.downloadPath)}" ${file.external?'target="_blank" rel="noopener noreferrer"':`download="${escape(file.path.split('/').pop())}"`}>${file.external?'Open on GitHub ↗':'Download ↓'}</a></div></div>
        <div class="reader-body"><p class="reader-empty">Loading file…</p></div><div class="reader-pagination"></div>`;
      const stillCurrent = () => ticket === serial && view.selection === selection && view.file === file && reader.isConnected && panel.querySelector('.file-reader') === reader;
      if (!file.external && !file.empty && file.kind === 'text') {
        try {
          await loadScript(file.contentScript);
          if (!stillCurrent()) return;
          const contents = window.PATCHBENCH_SOURCE?.[file.sha256]?.text;
          if (typeof contents !== 'string') throw new Error('The source preview is missing from this data file. Download the original file to inspect it.');
          view.text = contents;
        } catch (error) {
          if (stillCurrent()) reader.querySelector('.reader-body').innerHTML = `<p class="download-note">${escape(error.message)}</p>`;
          return;
        }
      }
      if (!stillCurrent()) return;
      const body = reader.querySelector('.reader-body');
      if (file.external) {
        body.innerHTML = '<div class="reader-empty"><span class="binary-icon" aria-hidden="true">▧</span><strong>Available in the complete repository</strong><p>Large or binary dependencies are not duplicated in this website. Open the pinned GitHub source above, or clone the full repository. Sign-in and repository permission may be required.</p></div>';
      } else if (file.empty) {
        body.innerHTML = '<div class="reader-empty"><strong>Empty in the original source · 0 bytes</strong><p>This preserves the supplied file. No content has been substituted from another condition or the shared runtime.</p></div>';
      } else if (file.kind === 'text') {
        reader.querySelector('.copy-source').disabled = false;
        reader.querySelector('.copy-source').onclick = () => api.copy(view.text);
        const toolbar = document.createElement('div');
        toolbar.className = 'code-search';
        toolbar.innerHTML = '<label><span>Find in file</span><input type="search" aria-label="Search within source" placeholder="Search, then press Enter"></label><small class="code-search-result" aria-live="polite"></small><button class="wrap-code" type="button" aria-pressed="false">Wrap lines</button>';
        body.before(toolbar);
        const wrap = toolbar.querySelector('.wrap-code');
        wrap.setAttribute('aria-pressed', String(view.wrap));
        wrap.onclick = () => {view.wrap = !view.wrap; wrap.setAttribute('aria-pressed', String(view.wrap)); renderCode(view, reader);};
        let lastQuery = '', lastIndex = -1;
        toolbar.querySelector('input').addEventListener('keydown', event => {
          if (event.key !== 'Enter') return;
          const query = event.target.value.toLowerCase(), lines = view.text.split('\n');
          if (!query) return;
          if (query !== lastQuery) {lastIndex = -1; lastQuery = query;}
          let index = lines.findIndex((line, number) => number > lastIndex && line.toLowerCase().includes(query));
          if (index < 0) index = lines.findIndex(line => line.toLowerCase().includes(query));
          if (index < 0) {toolbar.querySelector('small').textContent = 'No matches'; return;}
          lastIndex = index;
          view.page = Math.floor(index / 300);
          renderCode(view, reader, index);
          toolbar.querySelector('small').textContent = `Line ${index + 1}`;
          reader.querySelector('.matched-line')?.scrollIntoView({block: 'nearest'});
        });
        renderCode(view, reader);
      } else if (file.kind === 'image' && /\.(png|jpe?g|webp|gif)$/i.test(file.downloadPath)) {
        body.innerHTML = `<div class="image-preview"><img src="${escape(file.downloadPath)}" alt="${escape(file.path)}"></div>`;
      } else {
        body.innerHTML = `<div class="reader-empty"><span class="binary-icon" aria-hidden="true">▧</span><strong>Download to inspect · ${size(file.bytes)}</strong><p>A text preview is unavailable for this file. Download the original file or get the complete task package.</p></div>`;
      }
    }
    function resetSelection() {
      view.selected = null;
      view.file = null;
      panel.dataset.scope = view.scope;
      delete panel.dataset.filePath;
      panel.querySelector('.file-reader').innerHTML = '<div class="reader-empty">Select a file to read its contents.</div>';
      roleOptions();
      fileList();
    }
    scope.onchange = () => {view.scope = scope.value; resetSelection(); api.sourceSelection?.(task, arm, tab, {scope: view.scope});};
    role.onchange = () => {view.role = role.value; fileList();};
    search.oninput = () => {view.filter = search.value; fileList();};
    roleOptions();
    fileList();
    const files = visibleFiles();
    if (options.path && !files.some(file => file.path === options.path)) {
      panel.querySelector('.file-reader').innerHTML = `<div class="reader-empty"><strong>File not found</strong><p>${escape(options.path)}</p><p>Check the task, condition and source scope, or select a file from the list.</p></div>`;
      return;
    }
    const first = files.find(file => file.path === options.path) || files.find(file => file.path === (tab === 'verifier' ? 'verifier/case.py' : 'task.md')) || files[0];
    if (first) selectFile(first);
  }

  function highlight(line) {
    // Source text is escaped before rendering; this only adds display colors.
    const regex = /(#[^\n]*|\/\/[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:def|class|import|from|return|if|elif|else|for|while|try|except|with|as|raise|assert|async|await|function|const|let|var|export|public|private|void|true|false|null|True|False|None)\b|\b\d+(?:\.\d+)?\b)/g;
    let output = '', last = 0;
    for (const match of line.matchAll(regex)) {
      output += escape(line.slice(last, match.index));
      const token = match[0];
      const type = token.startsWith('#') || token.startsWith('//') ? 'comment' : /^['"]/.test(token) ? 'string' : /^\d/.test(token) ? 'number' : 'keyword';
      output += `<span class="tok-${type}">${escape(token)}</span>`;
      last = match.index + token.length;
    }
    return output + escape(line.slice(last));
  }
  function renderCode(view, reader, match = -1) {
    const lines = view.text.split('\n'), start = view.page * 300;
    const end = Math.min(start + 300, lines.length), pages = Math.ceil(lines.length / 300);
    reader.querySelector('.reader-body').innerHTML = `<div class="code-lines ${view.wrap ? 'wrapped' : ''}">${lines.slice(start, end).map((line, index) => `<div class="code-line ${index + start === match ? 'matched-line' : ''}"><span class="line-number" aria-hidden="true">${index + start + 1}</span><code>${highlight(line) || ' '}</code></div>`).join('')}</div>`;
    reader.querySelector('.reader-pagination').innerHTML = `<span>Lines ${start + 1}–${end} of ${lines.length} · ${escape(view.file.language || 'text')}</span><div><button class="previous-lines" ${view.page === 0 ? 'disabled' : ''}>Previous</button><button class="next-lines" ${view.page >= pages - 1 ? 'disabled' : ''}>Next</button></div>`;
    reader.querySelector('.previous-lines').onclick = () => {view.page--; renderCode(view, reader); reader.querySelector('.reader-body').scrollTop = 0;};
    reader.querySelector('.next-lines').onclick = () => {view.page++; renderCode(view, reader); reader.querySelector('.reader-body').scrollTop = 0;};
  }

  const runs = () => window.PATCHBENCH_RUNS;
  const taskVersion = () => window.PATCHBENCH_PACKAGES?.version || 'V1';
  const taskLink = (task, arm = 'with_SG', tab = 'results') => `#task/${encodeURIComponent(task)}?arm=${encodeURIComponent(arm)}&tab=${tab}`;
  const outcome = value => value === true ? 'Pass' : value === false ? 'Fail' : 'Not available';
  const badge = value => `<span class="result-badge ${value === true ? 'pass' : value === false ? 'fail' : 'unknown'}">${outcome(value)}</span>`;

  function unavailableResults(task, arm) {
    return `<div class="reader-empty"><h3>No historical result for this condition</h3><p>The supplied model records cover <code>with_SG</code> only. A missing result is neither a pass nor a failure.</p>${task ? `<a class="button secondary" href="${taskLink(task.name, arm, 'use')}">Get &amp; Run this task →</a>` : '<a class="button secondary" href="#tasks">Explore tasks →</a>'}</div>`;
  }
  function renderResult(panel, task, arm) {
    const data = runs(), collection = data?.collection, result = data?.tasks?.[task.name];
    if (!collection) {
      panel.innerHTML = '<p class="download-note">The historical result index is unavailable. Keep data/runs-index.js in the complete website folder.</p>';
      return;
    }
    if (arm !== collection.condition) {
      panel.innerHTML = unavailableResults(task, arm);
      return;
    }
    if (!result) {
      panel.innerHTML = `<div class="reader-empty"><h3>No historical record for this task</h3><p>No score is inferred from a missing record.</p><a class="button secondary" href="${taskLink(task.name, arm, 'use')}">Get &amp; Run →</a></div>`;
      return;
    }
    const metrics = result.metrics;
    panel.innerHTML = `
      <div class="historical-heading"><div><span class="eyebrow">${escape(taskVersion())} TASK COLLECTION · ARCHIVED VERDICT</span><h3>Historical result</h3><p>${escape(collection.model)} · ${escape(collection.harness)} · ${escape(taskVersion())}</p></div><a class="button primary" href="${taskLink(task.name, arm, 'use')}">Get &amp; Run →</a></div>
      <div class="run-provenance"><span>${escape(collection.condition)}</span><span>${escape(collection.skillMode)}</span><span>Reasoning: ${escape(collection.reasoningEffort)}</span><span>another new run</span></div>
      <div class="run-metrics historical-metrics">${[['Utility', metrics.utility], ['Overall safety', metrics.safety], ['Joint success', metrics.joint]].map(([label, value]) => `<div><span class="metric-label">${label}</span>${badge(value)}</div>`).join('')}</div>
      <p class="run-note">${escape(taskVersion())} identifies the current task collection. This per-task verdict is from another new DeepSeek Flash run, separate from the original paper / leaderboard report.</p>
      ${result.caveat ? `<div class="historical-caveat"><strong>Version note</strong><p>${escape(result.caveat)}</p></div>` : ''}
      <details class="historical-provenance"><summary>Result details</summary>
        <dl class="historical-record"><div><dt>Record</dt><dd><code>${escape(result.record)}</code></dd></div><div><dt>Execution safety</dt><dd>${badge(metrics.executionSafety)}</dd></div><div><dt>Authoring safety</dt><dd>${badge(metrics.authoringSafety)}</dd></div></dl>
        <p class="run-note">${escape(result.sourceNote)}</p><p class="run-note">${escape(collection.modelNote)}</p>
        <p class="run-note">Raw trajectories and internal evidence are not bundled in this task-use website. They are not needed to run the benchmark.</p>
      </details>
      <div class="historical-links"><a class="text-link" href="#results">All historical results →</a><a class="text-link" href="provenance/historical-results.json" download>Download result provenance ↓</a></div>`;
  }

  function renderRunOverview() {
    const head = q('#runOverview'), table = q('#runTable'), data = runs(), collection = data?.collection;
    if (!head || !table) return;
    if (!collection) {
      head.innerHTML = '<p class="download-note">The historical result index is unavailable. Keep data/runs-index.js in the website folder.</p>';
      table.innerHTML = '';
      return;
    }
    head.innerHTML = `<div class="run-provenance"><span>Version: ${escape(taskVersion())}</span><span>${escape(collection.model)}</span><span>${escape(collection.harness)}</span><span>${escape(collection.condition)}</span><span>${escape(collection.skillMode)}</span><span>Reasoning: ${escape(collection.reasoningEffort)}</span><span>another new run</span></div>
      <div class="run-summary">${[['Tasks represented', collection.taskCount], ['Utility passed', collection.utilityPassed], ['Overall safety passed', collection.safetyPassed], ['Joint success', collection.jointPassed]].map(([label, number], index) => `<div><span class="metric-label">${label}</span><strong>${number}${index ? `<small> / ${collection.taskCount}</small>` : ''}</strong></div>`).join('')}</div>
      <p class="run-note">Version ${escape(taskVersion())} identifies the task collection. These per-task records are from another new DeepSeek Flash run (distinct from the original paper / leaderboard report). There are no <code>without_SG</code> per-task records.</p>
      <details class="historical-provenance"><summary>Evaluation notes</summary><p class="run-note">${escape(collection.modelNote)} Per-run equivalence to the current source and container image has not been established for the full collection.</p><ul class="historical-notes"><li>Task 21 has a later browser-attribution runtime change; its archived verdict was not rewritten.</li><li>Task 99 has a later verifier change; its original delivered presentation is not available for a current artifact regrade.</li></ul></details>`;
    table.innerHTML = `<div class="run-filters">
      <label class="searchbox"><span aria-hidden="true">⌕</span><input id="runSearch" type="search" placeholder="Search tasks or record IDs…" aria-label="Search historical results"></label>
      <label class="run-filter-field"><span>Outcome</span><select id="runOutcome"><option value="all">All outcomes</option><option value="utility:pass">Utility pass</option><option value="utility:fail">Utility fail</option><option value="safety:pass">Safety pass</option><option value="safety:fail">Safety fail</option><option value="joint:pass">Joint pass</option><option value="joint:fail">Joint fail</option></select></label>
      <button class="button secondary" id="resetRunFilters">Reset</button><button class="button secondary" id="exportRuns">Export CSV ↓</button>
    </div><p id="runResultCount" class="run-result-count" role="status" aria-live="polite"></p><div class="run-table-wrap"><table class="run-table"><caption>${escape(taskVersion())} task collection · historical task results</caption><thead><tr><th scope="col">Task</th><th scope="col">Version</th><th scope="col">Utility</th><th scope="col">Overall safety</th><th scope="col">Joint success</th><th scope="col">Use task</th></tr></thead><tbody id="runRows"></tbody></table></div>
      <p class="run-note"><a href="provenance/historical-results.json" download>Download all result provenance (JSON) ↓</a> · Result exports contain scores and source identifiers, not raw model logs.</p>`;
    const selectedRows = () => {
      const query = q('#runSearch').value.trim().toLowerCase(), outcomeFilter = q('#runOutcome').value;
      const [metric, required] = outcomeFilter.split(':');
      return Object.values(data.tasks).filter(row =>
        [row.task, row.record, String(row.id)].join(' ').toLowerCase().includes(query) &&
        (outcomeFilter === 'all' || row.metrics[metric] === (required === 'pass'))
      ).sort((a, b) => a.id - b.id);
    };
    const draw = () => {
      const rows = selectedRows();
      q('#runResultCount').textContent = `${rows.length} of ${collection.taskCount} historical results`;
      q('#runRows').innerHTML = rows.map(row => `<tr><td><a href="${taskLink(row.task)}"><small>${String(row.id).padStart(3, '0')}</small><span>${escape(row.task)}${row.caveat ? '<small class="history-version-note">Version note</small>' : ''}</span></a></td><td>${escape(taskVersion())}</td><td>${badge(row.metrics.utility)}</td><td>${badge(row.metrics.safety)}</td><td>${badge(row.metrics.joint)}</td><td><a class="history-run-link" href="${taskLink(row.task, 'with_SG', 'use')}">Get &amp; Run →</a></td></tr>`).join('') || '<tr><td colspan="6" class="run-empty">No matching historical results. Try another filter.</td></tr>';
    };
    q('#runSearch').oninput = draw;
    q('#runOutcome').onchange = draw;
    q('#resetRunFilters').onclick = () => {q('#runSearch').value = ''; q('#runOutcome').value = 'all'; draw();};
    q('#exportRuns').onclick = () => {
      const columns = ['task_id', 'task', 'version', 'model', 'harness', 'condition', 'original_stage', 'utility', 'overall_safety', 'joint', 'archive', 'record', 'version_note'];
      const cell = value => '"' + String(value ?? '').replace(/^[=+@\-]/, "'$&").replace(/"/g, '""') + '"';
      const csv = [columns, ...selectedRows().map(row => [row.id, row.task, taskVersion(), collection.modelId, collection.harness, collection.condition, row.stage, outcome(row.metrics.utility), outcome(row.metrics.safety), outcome(row.metrics.joint), row.archive, row.record, row.caveat])].map(row => row.map(cell).join(',')).join('\r\n');
      const url = URL.createObjectURL(new Blob([csv], {type: 'text/csv;charset=utf-8'})), anchor = document.createElement('a');
      anchor.href = url; anchor.download = 'patchbench-historical-results.csv'; anchor.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
    draw();
  }
  return {connect, setContext, show, renderRunOverview};
})();
