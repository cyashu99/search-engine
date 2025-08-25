function initCustomSelect(rootId){
  const root = document.getElementById(rootId);
  if(!root) return;
  const trigger = root.querySelector('.select-trigger');
  const list    = root.querySelector('.select-list');
  const valueEl = root.querySelector('#boolSelectValue');
  const hidden  = root.querySelector('input[type="hidden"][name="bool_op"]');
  const options = Array.from(list.querySelectorAll('[role="option"]'));
  let open = false, idx = options.findIndex(o => o.getAttribute('aria-selected') === 'true');
  if(idx < 0) idx = 0;

  const setSelected = (i) => {
    options.forEach((o, k) => o.setAttribute('aria-selected', k===i ? 'true' : 'false'));
    const val = options[i].dataset.value;
    valueEl.textContent = val;
    hidden.value = val;
  };

  const openList = () => {
    if(root.getAttribute('aria-disabled') === 'true') return;
    open = true;
    root.setAttribute('aria-expanded','true');
    trigger.setAttribute('aria-expanded','true');
    list.focus({preventScroll:true});
  };

  const closeList = () => {
    open = false;
    root.setAttribute('aria-expanded','false');
    trigger.setAttribute('aria-expanded','false');
    trigger.focus({preventScroll:true});
  };

  trigger.addEventListener('click', () => open ? closeList() : openList());

  options.forEach((opt, i) => {
    opt.addEventListener('click', () => { setSelected(i); closeList(); });
  });

  list.addEventListener('keydown', (e) => {
    if(e.key === 'Escape'){ e.preventDefault(); return closeList(); }
    if(e.key === 'Enter'){ e.preventDefault(); return closeList(); }
    if(e.key === 'ArrowDown'){ e.preventDefault(); idx = (idx+1)%options.length; setSelected(idx); }
    if(e.key === 'ArrowUp'){ e.preventDefault(); idx = (idx-1+options.length)%options.length; setSelected(idx); }
  });

  document.addEventListener('click', (e) => {
    if(open && !root.contains(e.target)) closeList();
  }, true);
}

function toggleFields() {
  const mode = document.querySelector('input[name="search_type"]:checked')?.value || 'normal';
  const normal   = document.getElementById('normalFields');
  const booleanF = document.getElementById('booleanFields');
  const phrase   = document.getElementById('phraseFields');

  const setGroupState = (el, active) => {
    if (!el) return;
    el.style.display = active ? 'grid' : 'none';
    el.querySelectorAll('input, select, textarea, button').forEach(ctrl => {
  if (ctrl.type !== 'radio') ctrl.disabled = !active;
      if (ctrl.tagName === 'INPUT' && ctrl.type !== 'hidden') {
        ctrl.toggleAttribute('required', active);
      }
    });
  };

  setGroupState(normal,   mode === 'normal' || mode === 'semantic');
  setGroupState(booleanF, mode === 'boolean');
  setGroupState(phrase,   mode === 'phrase');

  // disable/enable custom select when Boolean mode toggles
  const custom = document.getElementById('boolSelect');
  if (custom) custom.setAttribute('aria-disabled', mode === 'boolean' ? 'false' : 'true');
}

window.addEventListener('DOMContentLoaded', () => {
  initCustomSelect('boolSelect');
  toggleFields();
  document.querySelectorAll('input[name="search_type"]').forEach(r => r.addEventListener('change', toggleFields));
  const results = document.getElementById('results');
  if (results && results.children.length > 0) {
    setTimeout(() => { results.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 0);
  }

  function highlightText(node, terms) {
    if (!node || !terms || terms.length === 0) return;
    const text = node.textContent || '';
    const uniq = Array.from(new Set(terms.map(t => (t || '').trim()).filter(Boolean)));
    if (uniq.length === 0) return;
    uniq.sort((a, b) => b.length - a.length);
    const safeTerms = uniq.map(t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    const re = new RegExp('(' + safeTerms.join('|') + ')', 'ig');
    node.innerHTML = text.replace(re, '<span class="highlight-term">$1</span>');
  }
  try {
    let terms = [];
    const form = document.getElementById('searchForm');
    const mode = document.querySelector('input[name="search_type"]:checked')?.value || 'normal';
    if (mode === 'boolean' && form) {
      const left = (form.querySelector('input[name="query"]')?.value || '').trim();
      const right = (form.querySelector('input[name="query2"]')?.value || '').trim();
      if (left) terms = terms.concat(left.split(/\s+/));
      if (right) terms = terms.concat(right.split(/\s+/));
      terms = terms.filter(t => !/^(AND|OR)$/i.test(t)).map(t => t.trim()).filter(Boolean);
    } else if (mode === 'phrase' && form) {
      const phrase = (form.querySelector('input[name="phrase"]')?.value || '').trim();
      if (phrase) {
        const p = phrase.replace(/^\"|\"$/g, '');
        terms = [p];
      }
    } else {
      const userQ = document.querySelector('.user-query');
      if (userQ) {
        terms = (userQ.textContent || '').split(/\s+/).filter(Boolean);
        terms = terms.filter(t => !/^(AND|OR)$/i.test(t));
      } else if (form) {
        const inputs = Array.from(form.querySelectorAll('input[type="text"], textarea'))
          .filter(el => el.offsetParent !== null && !el.disabled);
        inputs.forEach(i => {
          const v = (i.value || '').trim();
          if (v) terms = terms.concat(v.split(/\s+/));
        });
        terms = terms.filter(t => !/^(AND|OR)$/i.test(t)).map(t => t.trim()).filter(Boolean);
      }
    }
    if (terms.length) document.querySelectorAll('.snippet').forEach(s => highlightText(s, terms));
  } catch (e) {
  }
  // Intercept form submit for semantic search and call API
  const form = document.getElementById('searchForm');
  if (form) {
    form.addEventListener('submit', async (ev) => {
      const mode = document.querySelector('input[name="search_type"]:checked')?.value || 'normal';
  if (mode !== 'semantic') return;
      ev.preventDefault();
      const fd = new FormData(form);
      const query = (fd.get('query') || '').toString().trim();
      if (!query) return;
      const k = parseInt(fd.get('k') || '5', 10) || 5;
      const resultsEl = document.getElementById('results');
      resultsEl.innerHTML = '';
      const userDiv = document.createElement('div');
      userDiv.className = 'user-query';
      userDiv.textContent = query;
      resultsEl.appendChild(userDiv);
      const loading = document.createElement('div');
      loading.className = 'result-item';
      loading.textContent = 'Searching...';
      resultsEl.appendChild(loading);
      try {
        const resp = await fetch('/api/semantic_search', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: query, k: k })
        });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        resultsEl.removeChild(loading);
        if (!data.results || data.results.length === 0) {
          const nores = document.createElement('div');
          nores.className = 'no-results';
          nores.textContent = 'No results found for your query.';
          resultsEl.appendChild(nores);
        } else {
          data.results.forEach(r => {
            const item = document.createElement('div');
            item.className = 'result-item';

            const pillRow = document.createElement('div');
            pillRow.style.display = 'flex';
            pillRow.style.gap = '8px';
            pillRow.style.alignItems = 'center';
            pillRow.style.marginBottom = '6px';
            pillRow.style.flexWrap = 'wrap';

            const titlePill = document.createElement('span');
            titlePill.className = 'pill pill-title';
            titlePill.textContent = r.title || 'Untitled';
            pillRow.appendChild(titlePill);

            if (r.chunk_index !== undefined && r.chunk_index !== null) {
              const chunkPill = document.createElement('span');
              chunkPill.className = 'pill pill-meta';
              chunkPill.textContent = `chunk ${r.chunk_index}`;
              pillRow.appendChild(chunkPill);
            }

            if (r.score !== undefined && r.score !== null) {
              const scorePill = document.createElement('span');
              scorePill.className = 'pill pill-score';
              scorePill.textContent = `score ${Number(r.score).toFixed(4)}`;
              pillRow.appendChild(scorePill);
            }

            item.appendChild(pillRow);

            const snippet = document.createElement('div');
            snippet.className = 'snippet';
            snippet.textContent = (r.text || '').slice(0, 400);
            item.appendChild(snippet);

            resultsEl.appendChild(item);
          });

                  const userQ = document.querySelector('.user-query');
                  if (userQ) {
                    const q = userQ.textContent || '';
                    const terms = q.split(/\s+/).filter(Boolean);
                    if (terms.length) {
                      document.querySelectorAll('.snippet').forEach(s => highlightText(s, terms));
                    }
                  }
        }
      } catch (err) {
        resultsEl.removeChild(loading);
        const errDiv = document.createElement('div');
        errDiv.className = 'no-results';
        errDiv.textContent = `Error running semantic search: ${err.message}`;
        resultsEl.appendChild(errDiv);
      }
    });
  }

  document.querySelectorAll('.clear-btn').forEach(btn => btn.addEventListener('click', (e) => {
    const form = document.getElementById('searchForm');
    if (form) {
      form.reset();
      form.querySelectorAll('input[type="text"]').forEach(i => i.value = '');
      const normal = form.querySelector('input[name="search_type"][value="normal"]');
      if (normal) normal.checked = true;
      const hidden = form.querySelector('input[name="bool_op"]');
      if (hidden) hidden.value = 'AND';
      const boolVal = document.getElementById('boolSelectValue');
      if (boolVal) boolVal.textContent = 'AND';
      toggleFields();
    }
    const results = document.getElementById('results');
    if (results) results.innerHTML = '';
  }));
});

// If the page was reloaded, clear all form fields and present a fresh form state
try {
  let isReload = false;
  const navEntries = performance.getEntriesByType && performance.getEntriesByType('navigation');
  if (navEntries && navEntries.length > 0) {
    isReload = navEntries[0].type === 'reload';
  } else if (performance.navigation) {
    isReload = performance.navigation.type === 1;
  }
  if (isReload) {
    const form = document.getElementById('searchForm');
    if (form) {
      form.reset();
      form.querySelectorAll('input[type="text"]').forEach(i => i.value = '');
      const normal = form.querySelector('input[name="search_type"][value="normal"]');
      if (normal) normal.checked = true;
      const hidden = form.querySelector('input[name="bool_op"]');
      if (hidden) hidden.value = 'AND';
      const boolVal = document.getElementById('boolSelectValue');
      if (boolVal) boolVal.textContent = 'AND';
      toggleFields();
    }
  }
} catch (e) {
}
