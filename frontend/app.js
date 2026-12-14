/* NEUROCRAM // AI — Frontend Controller */

(() => {
  'use strict';

  // === State ===
  const state = {
    files: [],
    isIndexed: false,
    totalChunks: 0,
    hasEnvKey: false,
    chatHistory: [],
    flashNotesMarkdown: '',
    examMode: 'MAKAUT / Semester',
    uploadCategory: 'notes',
    examData: null,
    predictivePaperMarkdown: '',
    activeQuestionTier: 'two_mark',
    checklistDone: {},
  };

  // === DOM References ===
  const el = {
    dropZone: document.getElementById('drop-zone'),
    dropZoneCatHint: document.getElementById('drop-zone-cat-hint'),
    catSlotBtns: document.querySelectorAll('.cat-slot-btn'),
    countSyl: document.getElementById('count-syl'),
    countPyq: document.getElementById('count-pyq'),
    countNotes: document.getElementById('count-notes'),
    uploadProgressWrap: document.getElementById('upload-progress-wrap'),
    uploadProgressStage: document.getElementById('upload-progress-stage'),
    uploadProgressTime: document.getElementById('upload-progress-time'),
    uploadProgressBar: document.getElementById('upload-progress-bar'),
    pdfInput: document.getElementById('pdf-input'),
    fileList: document.getElementById('file-list'),
    fileCountBadge: document.getElementById('file-count-badge'),
    initIndexBtn: document.getElementById('init-index-btn'),
    indexBtnLabel: document.getElementById('index-btn-label'),
    indexProgressWrap: document.getElementById('index-progress-wrap'),
    indexProgressStage: document.getElementById('index-progress-stage'),
    indexProgressPct: document.getElementById('index-progress-pct'),
    indexProgressBar: document.getElementById('index-progress-bar'),
    indexMetrics: document.getElementById('index-metrics'),
    indexChunksLabel: document.getElementById('index-chunks-label'),

    apiKeyToggle: document.getElementById('api-key-toggle'),
    apiKeyBody: document.getElementById('api-key-body'),
    apiKeyChevron: document.getElementById('api-key-chevron'),
    apiKeyInput: document.getElementById('api-key-input'),
    toggleKeyVis: document.getElementById('toggle-key-vis'),
    envKeyBadge: document.getElementById('env-key-badge'),
    footerModelName: document.getElementById('footer-model-name'),

    systemTickerText: document.getElementById('system-ticker-text'),
    statusPulseDot: document.getElementById('status-pulse-dot'),
    headerDocStat: document.getElementById('header-doc-stat'),
    headerIndexStat: document.getElementById('header-index-stat'),

    tabBtns: document.querySelectorAll('.tab-btn'),
    tabPanels: document.querySelectorAll('.tab-panel'),

    chatMessages: document.getElementById('chat-messages'),
    chatTyping: document.getElementById('chat-typing'),
    chatForm: document.getElementById('chat-form'),
    chatInput: document.getElementById('chat-input'),
    chatSendBtn: document.getElementById('chat-send-btn'),
    clearChatBtn: document.getElementById('clear-chat-btn'),
    promptChips: document.querySelectorAll('.prompt-chip'),

    notesFocusInput: document.getElementById('notes-focus-input'),
    generateNotesBtn: document.getElementById('generate-notes-btn'),
    copyMdBtn: document.getElementById('copy-md-btn'),
    exportMdBtn: document.getElementById('export-md-btn'),
    notesLoading: document.getElementById('notes-loading'),
    notesEmpty: document.getElementById('notes-empty'),
    notesBento: document.getElementById('notes-bento'),
    notesTldr: document.getElementById('notes-tldr'),
    notesSourcesTag: document.getElementById('notes-sources-tag'),
    notesConcepts: document.getElementById('notes-concepts'),
    notesBullets: document.getElementById('notes-bullets'),
    notesFormulas: document.getElementById('notes-formulas'),

    modePills: document.querySelectorAll('.mode-pill'),
    examFocusInput: document.getElementById('exam-focus-input'),
    targetExamInput: document.getElementById('target-exam-input'),
    paperPatternInput: document.getElementById('paper-pattern-input'),
    downloadPaperBtn: document.getElementById('download-paper-btn'),
    downloadPaperInlineBtn: document.getElementById('download-paper-inline-btn'),
    runExamBtn: document.getElementById('run-exam-btn'),
    examLoading: document.getElementById('exam-loading'),
    examEmpty: document.getElementById('exam-empty'),
    examResults: document.getElementById('exam-results'),
    examStrategy: document.getElementById('exam-strategy'),
    examModeBadge: document.getElementById('exam-mode-badge'),
    radarCorpusBadge: document.getElementById('radar-corpus-badge'),
    radarRepeatedList: document.getElementById('radar-repeated-list'),
    radarModuleBars: document.getElementById('radar-module-bars'),
    predictivePaperTitle: document.getElementById('predictive-paper-title'),
    predictivePaperMeta: document.getElementById('predictive-paper-meta'),
    predictivePaperSections: document.getElementById('predictive-paper-sections'),
    examRoiList: document.getElementById('exam-roi-list'),
    checklistPctBadge: document.getElementById('checklist-pct-badge'),
    checklistProgressBar: document.getElementById('checklist-progress-bar'),
    bossChecklist: document.getElementById('boss-checklist'),
    qtierPills: document.querySelectorAll('.qtier-pill'),
    examQuestionsGrid: document.getElementById('exam-questions-grid'),

    toastContainer: document.getElementById('toast-container'),
  };

  // === Utilities ===
  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatBytes(bytes) {
    if (!bytes) return '0 B';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function getApiKey() {
    return (el.apiKeyInput.value || '').trim();
  }

  function showToast(tag, message, type = 'info') {
    const toast = document.createElement('div');
    const typeClass =
      type === 'error' ? 'toast-error' : type === 'success' ? 'toast-success' : '';
    const tagColor =
      type === 'error'
        ? 'text-magentaNeon'
        : type === 'success'
        ? 'text-limeNeon'
        : 'text-cyanNeon';

    toast.className = `toast-item ${typeClass} rounded-lg px-3.5 py-2.5 border border-slate-700/80`;
    toast.innerHTML = `
      <div class="font-mono text-[11px] font-bold ${tagColor}">${escapeHtml(tag)}</div>
      <div class="text-xs text-slate-200 mt-0.5 leading-snug">${escapeHtml(message)}</div>
    `;
    el.toastContainer.appendChild(toast);

    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(16px)';
      toast.style.transition = 'all 0.25s ease';
      setTimeout(() => toast.remove(), 260);
    }, 3600);
  }

  async function apiFetch(url, options = {}, timeoutMs = 90000) {
    const headers = new Headers(options.headers || {});
    const key = getApiKey();
    if (key) {
      headers.set('x-gemini-api-key', key);
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const res = await fetch(url, { ...options, headers, signal: controller.signal });
      let data = {};
      try {
        data = await res.json();
      } catch {
        data = {};
      }
      if (!res.ok) {
        const detail = data.detail || `Request failed (${res.status})`;
        throw new Error(detail);
      }
      return data;
    } catch (err) {
      if (err.name === 'AbortError') {
        throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)}s. Check your API key, network, or PDF size.`);
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  // === Status & Sidebar Rendering ===
  function syncStatusUI(status) {
    state.files = status.files || [];
    state.isIndexed = Boolean(status.is_indexed);
    state.totalChunks = status.total_chunks || 0;
    if (typeof status.has_env_api_key === 'boolean') {
      state.hasEnvKey = status.has_env_api_key;
    }
    if (status.generation_model && el.footerModelName) {
      el.footerModelName.textContent = status.generation_model;
    }

    // Env key badge
    if (state.hasEnvKey) {
      el.envKeyBadge.textContent = '.ENV OK';
      el.envKeyBadge.className =
        'font-mono text-[9px] px-1.5 py-0.5 rounded bg-limeNeon/15 text-limeNeon border border-limeNeon/40';
    } else if (getApiKey()) {
      el.envKeyBadge.textContent = 'KEY SET';
      el.envKeyBadge.className =
        'font-mono text-[9px] px-1.5 py-0.5 rounded bg-cyanNeon/15 text-cyanNeon border border-cyanNeon/40';
    } else {
      el.envKeyBadge.textContent = 'REQUIRED';
      el.envKeyBadge.className =
        'font-mono text-[9px] px-1.5 py-0.5 rounded bg-magentaNeon/15 text-magentaNeon border border-magentaNeon/40';
    }

    // Category counts strip
    const counts = status.category_counts || {
      syllabus: state.files.filter((f) => f.doc_category === 'syllabus').length,
      pyq: state.files.filter((f) => f.doc_category === 'pyq').length,
      notes: state.files.filter((f) => (f.doc_category || 'notes') === 'notes').length,
    };
    if (el.countSyl) el.countSyl.textContent = counts.syllabus || 0;
    if (el.countPyq) el.countPyq.textContent = counts.pyq || 0;
    if (el.countNotes) el.countNotes.textContent = counts.notes || 0;

    // File pills
    el.fileCountBadge.textContent = `${state.files.length} PDF${state.files.length === 1 ? '' : 's'}`;
    el.headerDocStat.innerHTML = `DOCS: <strong class="text-slate-200">${state.files.length}</strong>`;

    const catBadgeMeta = {
      syllabus: {
        label: 'SYLLABUS',
        cls: 'bg-cyanNeon/15 text-cyanNeon border-cyanNeon/40',
      },
      pyq: {
        label: 'PYQ',
        cls: 'bg-magentaNeon/15 text-magentaNeon border-magentaNeon/40',
      },
      notes: {
        label: 'NOTES',
        cls: 'bg-limeNeon/15 text-limeNeon border-limeNeon/40',
      },
    };

    if (state.files.length === 0) {
      el.fileList.innerHTML = `
        <div id="empty-files-hint" class="font-mono text-[11px] text-slate-500 border border-dashed border-slate-700/80 rounded-lg px-3 py-2.5 text-center">
          No PDFs ingested yet.
        </div>`;
    } else {
      el.fileList.innerHTML = state.files
        .map((f) => {
          const cat = f.doc_category || 'notes';
          const badge = catBadgeMeta[cat] || catBadgeMeta.notes;
          const mode = f.extraction_mode || 'digital';
          const ocrCount = Number(f.ocr_pages || 0);
          const modeBadge =
            mode === 'ocr' || mode === 'hybrid'
              ? `<span class="px-1.5 py-0.2 rounded bg-magentaNeon/15 text-magentaNeon border border-magentaNeon/40" title="${ocrCount} page(s) extracted via Gemini Vision OCR">[VISION OCR ACTIVATED${ocrCount ? ` • ${ocrCount}P` : ''}]</span>`
              : `<span class="px-1.5 py-0.2 rounded bg-cyanNeon/10 text-cyanNeon/90 border border-cyanNeon/30" title="Fast digital text layer extracted">[DIGITAL PDF]</span>`;
          return `
          <div class="file-pill rounded-lg px-2.5 py-2 flex items-center justify-between gap-2">
            <div class="min-w-0 flex-1">
              <div class="font-mono text-[11px] text-slate-100 truncate" title="${escapeHtml(f.filename)}">
                ${escapeHtml(f.filename)}
              </div>
              <div class="flex flex-wrap items-center gap-1.5 mt-1 font-mono text-[10px] text-slate-400">
                <button
                  type="button"
                  data-cycle-cat="${escapeHtml(f.doc_id)}"
                  data-current-cat="${escapeHtml(cat)}"
                  title="Click to cycle tag: SYLLABUS -> PYQ -> NOTES"
                  class="cycle-cat-btn px-1.5 py-0.2 rounded border ${badge.cls} hover:brightness-125 transition-all"
                >[${badge.label}]</button>
                ${modeBadge}
                <span class="px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 border border-slate-700">${f.page_count}P</span>
                <span>${formatBytes(f.size_bytes)}</span>
              </div>
            </div>
            <button
              type="button"
              data-delete-id="${escapeHtml(f.doc_id)}"
              title="Remove PDF"
              class="delete-file-btn w-6 h-6 rounded flex items-center justify-center text-slate-400 hover:text-magentaNeon hover:bg-magentaNeon/10 transition-colors font-mono text-xs"
            >✕</button>
          </div>`;
        })
        .join('');

      el.fileList.querySelectorAll('.delete-file-btn').forEach((btn) => {
        btn.addEventListener('click', () => handleDeleteFile(btn.dataset.deleteId));
      });
      el.fileList.querySelectorAll('.cycle-cat-btn').forEach((btn) => {
        btn.addEventListener('click', () =>
          handleCycleFileCategory(btn.dataset.cycleCat, btn.dataset.currentCat)
        );
      });
    }

    // Index status indicators
    if (state.isIndexed) {
      el.indexMetrics.classList.remove('hidden');
      el.indexChunksLabel.textContent = `${state.totalChunks} CHUNKS`;
      el.headerIndexStat.innerHTML = `INDEX: <strong class="text-limeNeon">ACTIVE (${state.totalChunks})</strong>`;
      el.systemTickerText.textContent = `SYSTEM ONLINE // RAG ENGINE READY (${state.totalChunks} VECTORS)`;
      el.statusPulseDot.className = 'pulse-dot bg-limeNeon';
    } else {
      el.indexMetrics.classList.add('hidden');
      el.headerIndexStat.innerHTML = `INDEX: <strong class="text-magentaNeon">STANDBY</strong>`;
      el.systemTickerText.textContent =
        state.files.length > 0
          ? 'SYSTEM ONLINE // CLICK INITIALIZE NEURAL INDEX'
          : 'SYSTEM ONLINE // RAG ENGINE READY';
      el.statusPulseDot.className = 'pulse-dot bg-cyanNeon';
    }
  }

  async function refreshHealth() {
    try {
      const status = await apiFetch('/api/health');
      syncStatusUI(status);
    } catch (err) {
      showToast('[CONNECTION ERROR]', err.message, 'error');
    }
  }

  // === File Upload & Deletion ===
  async function handlePdfUpload(fileListObj) {
    const files = Array.from(fileListObj || []).filter(
      (f) => f.type === 'application/pdf' || f.name.toLowerCase().endsWith('.pdf')
    );

    if (files.length === 0) {
      showToast('[INVALID FILE]', 'Please select valid PDF files only.', 'error');
      return;
    }

    const formData = new FormData();
    files.forEach((f) => formData.append('files', f));
    formData.append('build_index', 'false');
    formData.append('doc_category', state.uploadCategory || 'notes');
    const key = getApiKey();
    if (key) formData.append('api_key', key);

    el.dropZone.classList.add('opacity-60', 'pointer-events-none');
    const uploadStart = performance.now();
    let uploadTimer = null;
    if (el.uploadProgressWrap) {
      el.uploadProgressWrap.classList.remove('hidden');
      el.uploadProgressWrap.classList.add('flex');
      el.uploadProgressStage.textContent = 'EXTRACTING PDF TEXT...';
      el.uploadProgressTime.textContent = '0.0s';
      el.uploadProgressBar.style.width = '25%';
      uploadTimer = setInterval(() => {
        const elapsed = (performance.now() - uploadStart) / 1000;
        el.uploadProgressTime.textContent = `${elapsed.toFixed(1)}s`;
        if (elapsed > 1.2) {
          el.uploadProgressStage.textContent = 'VISION OCR SCANNING PAGES...';
          el.uploadProgressBar.style.width = `${Math.min(92, 45 + elapsed * 4)}%`;
        }
      }, 250);
    }

    try {
      const data = await apiFetch(
        '/api/upload',
        {
          method: 'POST',
          body: formData,
        },
        180000
      );
      if (uploadTimer) clearInterval(uploadTimer);
      if (el.uploadProgressBar) el.uploadProgressBar.style.width = '100%';

      syncStatusUI(data.status);
      const uploaded = data.uploaded || [];
      const count = uploaded.length;
      const totalOcrPages = uploaded.reduce((sum, f) => sum + (f.ocr_pages || 0), 0);

      if (totalOcrPages > 0) {
        showToast(
          '[VISION OCR ACTIVATED]',
          `Transcribed ${totalOcrPages} scanned page(s) across ${count} PDF(s). Ready to index.`,
          'success'
        );
      } else {
        showToast(
          '[UPLOAD COMPLETE]',
          `${count} digital PDF${count === 1 ? '' : 's'} parsed and staged for indexing.`,
          'success'
        );
      }

      if (data.warnings && data.warnings.length > 0) {
        showToast('[PARTIAL WARNING]', data.warnings.join(' | '), 'error');
      }
    } catch (err) {
      if (uploadTimer) clearInterval(uploadTimer);
      showToast('[UPLOAD FAILED]', err.message, 'error');
    } finally {
      if (uploadTimer) clearInterval(uploadTimer);
      if (el.uploadProgressWrap) {
        setTimeout(() => {
          el.uploadProgressWrap.classList.add('hidden');
          el.uploadProgressWrap.classList.remove('flex');
        }, 700);
      }
      el.dropZone.classList.remove('opacity-60', 'pointer-events-none');
      el.pdfInput.value = '';
    }
  }

  async function handleDeleteFile(docId) {
    try {
      const data = await apiFetch(`/api/files/${encodeURIComponent(docId)}`, {
        method: 'DELETE',
      });
      syncStatusUI(data.status);
      showToast('[FILE REMOVED]', 'Document removed. Re-initialize index before querying.', 'info');
    } catch (err) {
      showToast('[DELETE FAILED]', err.message, 'error');
    }
  }

  async function handleCycleFileCategory(docId, currentCat) {
    const order = ['syllabus', 'pyq', 'notes'];
    const nextCat = order[(order.indexOf(currentCat) + 1) % order.length];
    try {
      const data = await apiFetch(`/api/files/${encodeURIComponent(docId)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ doc_category: nextCat }),
      });
      syncStatusUI(data.status);
      showToast('[TAG UPDATED]', `Tagged as [${nextCat.toUpperCase()}].`, 'success');
    } catch (err) {
      showToast('[TAG UPDATE FAILED]', err.message, 'error');
    }
  }

  function setUploadCategory(cat) {
    state.uploadCategory = cat;
    el.catSlotBtns.forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.category === cat);
    });
    const labels = {
      syllabus: { text: 'Tagging as: [SYLLABUS] • Multi-PDF', cls: 'font-mono text-[10px] text-cyanNeon mt-1' },
      pyq: { text: 'Tagging as: [PYQ PAPERS] • Multi-PDF', cls: 'font-mono text-[10px] text-magentaNeon mt-1' },
      notes: { text: 'Tagging as: [STUDY NOTES] • Multi-PDF', cls: 'font-mono text-[10px] text-limeNeon mt-1' },
    };
    const meta = labels[cat] || labels.notes;
    if (el.dropZoneCatHint) {
      el.dropZoneCatHint.textContent = meta.text;
      el.dropZoneCatHint.className = meta.cls;
    }
  }

  // === Neural Indexing with Animated Progress ===
  async function handleInitializeIndex() {
    if (state.files.length === 0) {
      showToast('[NO PDFs]', 'Drop at least one PDF into the DATA INGESTION ZONE first.', 'error');
      return;
    }

    el.initIndexBtn.disabled = true;
    el.indexBtnLabel.textContent = 'INDEXING...';
    el.indexProgressWrap.classList.remove('hidden');
    el.indexProgressWrap.classList.add('flex');

    const startedAt = performance.now();
    const stages = [
      { pct: 22, label: 'CHUNKING LECTURE PAGES...' },
      { pct: 55, label: 'GENERATING GEMINI EMBEDDINGS...' },
      { pct: 84, label: 'BUILDING FAISS VECTOR INDEX...' },
    ];

    let stageIdx = 0;
    el.indexProgressBar.style.width = `${stages[0].pct}%`;
    el.indexProgressPct.textContent = '0.0s';
    el.indexProgressStage.textContent = stages[0].label;

    const timer = setInterval(() => {
      const elapsedSec = ((performance.now() - startedAt) / 1000).toFixed(1);
      if (Number(elapsedSec) > 1.8) stageIdx = 2;
      else if (Number(elapsedSec) > 0.7) stageIdx = 1;
      const smoothPct = Math.min(94, stages[stageIdx].pct + Math.floor(Number(elapsedSec) * 1.5));
      el.indexProgressBar.style.width = `${smoothPct}%`;
      el.indexProgressPct.textContent = `${elapsedSec}s`;
      el.indexProgressStage.textContent = stages[stageIdx].label;
    }, 250);

    try {
      const data = await apiFetch('/api/index', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: getApiKey() || null }),
      });

      clearInterval(timer);
      el.indexProgressBar.style.width = '100%';
      el.indexProgressPct.textContent = '100%';
      el.indexProgressStage.textContent = 'NEURAL INDEX READY';

      syncStatusUI(data.status);
      showToast(
        '[NEURAL INDEX READY]',
        `Indexed ${data.index_stats.total_chunks} chunks across ${data.index_stats.files_indexed} file(s).`,
        'success'
      );

      setTimeout(() => {
        el.indexProgressWrap.classList.add('hidden');
        el.indexProgressWrap.classList.remove('flex');
      }, 1200);
    } catch (err) {
      clearInterval(timer);
      el.indexProgressWrap.classList.add('hidden');
      el.indexProgressWrap.classList.remove('flex');
      showToast('[INDEX ERROR]', err.message, 'error');
    } finally {
      el.initIndexBtn.disabled = false;
      el.indexBtnLabel.textContent = 'INITIALIZE NEURAL INDEX';
    }
  }

  // === Tab Navigation ===
  function switchTab(tabName) {
    el.tabBtns.forEach((btn) => {
      const isActive = btn.dataset.tab === tabName;
      btn.classList.toggle('active', isActive);
      btn.setAttribute('aria-selected', String(isActive));
    });

    el.tabPanels.forEach((panel) => {
      const isMatch = panel.id === `panel-${tabName}`;
      panel.classList.toggle('hidden', !isMatch);
      panel.classList.toggle('flex', isMatch);
      panel.classList.toggle('active', isMatch);
    });
  }

  // === Module 1: NEURAL CHAT ===
  function renderMarkdown(mdText) {
    if (window.marked && window.DOMPurify) {
      window.marked.setOptions({
        breaks: true,
        gfm: true,
      });
      const rawHtml = window.marked.parse(mdText || '');
      return window.DOMPurify.sanitize(rawHtml);
    }
    return `<p>${escapeHtml(mdText)}</p>`;
  }

  function appendChatMessage(role, content, citations = []) {
    const wrapper = document.createElement('div');
    wrapper.className = `chat-msg ${role === 'user' ? 'user-msg' : 'ai-msg'}`;

    const metaLabel = role === 'user' ? 'STUDENT // QUERY' : 'NEUROCRAM // AI';
    const metaColor = role === 'user' ? 'text-magentaNeon' : 'text-cyanNeon';

    let bodyHtml = '';
    if (role === 'user') {
      bodyHtml = `<div class="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">${escapeHtml(content)}</div>`;
    } else {
      bodyHtml = `<div class="prose-cyber text-sm text-slate-200 leading-relaxed">${renderMarkdown(content)}</div>`;
    }

    let citationsHtml = '';
    if (role === 'assistant' && citations && citations.length > 0) {
      const tags = citations
        .map(
          (c) => `
          <button
            type="button"
            class="citation-tag"
            data-snippet="${escapeHtml(c.snippet)}"
            data-source="${escapeHtml(c.filename)} (p. ${c.page_num})"
            title="${escapeHtml(c.snippet)}"
          >
            <span>◈</span>
            <span>${escapeHtml(c.filename)} • p.${c.page_num}</span>
            <span class="text-limeNeon">${Math.round((c.score || 0) * 100)}%</span>
          </button>`
        )
        .join('');
      citationsHtml = `
        <div class="mt-3 pt-2.5 border-t border-slate-700/60 flex flex-wrap items-center gap-1.5">
          <span class="font-mono text-[10px] text-slate-400 mr-1">SOURCES:</span>
          ${tags}
        </div>`;
    }

    wrapper.innerHTML = `
      <div class="msg-meta font-mono text-[10px] ${metaColor} mb-1.5 flex items-center gap-2">
        <span>${metaLabel}</span>
      </div>
      ${bodyHtml}
      ${citationsHtml}
    `;

    // Syntax highlight any code blocks
    if (window.hljs && role === 'assistant') {
      wrapper.querySelectorAll('pre code').forEach((block) => {
        window.hljs.highlightElement(block);
      });
    }

    // Citation click preview toast
    wrapper.querySelectorAll('.citation-tag').forEach((tag) => {
      tag.addEventListener('click', () => {
        showToast(`[SOURCE: ${tag.dataset.source}]`, tag.dataset.snippet, 'info');
      });
    });

    el.chatMessages.appendChild(wrapper);
    el.chatMessages.scrollTop = el.chatMessages.scrollHeight;
  }

  async function sendChatMessage(questionText) {
    const question = (questionText || '').trim();
    if (!question) return;

    appendChatMessage('user', question);
    el.chatInput.value = '';
    el.chatInput.style.height = 'auto';

    el.chatTyping.classList.remove('hidden');
    el.chatTyping.classList.add('flex');
    el.chatSendBtn.disabled = true;

    try {
      const data = await apiFetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question,
          history: state.chatHistory,
          api_key: getApiKey() || null,
        }),
      });

      state.chatHistory.push({ role: 'user', content: question });
      state.chatHistory.push({ role: 'assistant', content: data.answer });
      if (state.chatHistory.length > 12) {
        state.chatHistory = state.chatHistory.slice(-12);
      }

      appendChatMessage('assistant', data.answer, data.citations || []);
    } catch (err) {
      appendChatMessage('assistant', `**Error:** ${err.message}`);
      showToast('[CHAT ERROR]', err.message, 'error');
    } finally {
      el.chatTyping.classList.add('hidden');
      el.chatTyping.classList.remove('flex');
      el.chatSendBtn.disabled = false;
      el.chatInput.focus();
    }
  }

  // === Module 2: FLASH NOTES ===
  async function handleGenerateNotes() {
    el.generateNotesBtn.disabled = true;
    el.notesEmpty.classList.add('hidden');
    el.notesBento.classList.add('hidden');
    el.notesLoading.classList.remove('hidden');

    try {
      const data = await apiFetch('/api/summarize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          focus_topic: el.notesFocusInput.value.trim() || null,
          api_key: getApiKey() || null,
        }),
      });

      state.flashNotesMarkdown = data.markdown_export || '';
      renderFlashNotes(data);
      el.copyMdBtn.disabled = !state.flashNotesMarkdown;
      el.exportMdBtn.disabled = !state.flashNotesMarkdown;
      showToast('[FLASH NOTES READY]', 'Bento summary synthesized from your PDFs.', 'success');
    } catch (err) {
      el.notesEmpty.classList.remove('hidden');
      showToast('[SUMMARY FAILED]', err.message, 'error');
    } finally {
      el.notesLoading.classList.add('hidden');
      el.generateNotesBtn.disabled = false;
    }
  }

  function renderFlashNotes(data) {
    el.notesTldr.textContent = data.tldr || '';
    const srcText = (data.sources || []).map((s) => `${s.filename} (${s.page_count}p)`).join(' • ');
    el.notesSourcesTag.textContent = srcText;

    el.notesConcepts.innerHTML = (data.core_concepts || [])
      .map(
        (c) => `
        <div class="rounded-xl bg-[#070A14]/90 border border-violetNeon/30 p-3.5 flex flex-col gap-1.5">
          <div class="font-display text-xs font-bold text-white tracking-wide">${escapeHtml(c.title)}</div>
          <p class="text-xs text-slate-300 leading-relaxed">${escapeHtml(c.explanation)}</p>
          <div class="mt-auto pt-1.5 font-mono text-[10px] text-cyanNeon">★ ${escapeHtml(c.importance)}</div>
        </div>`
      )
      .join('');

    el.notesBullets.innerHTML = (data.cheat_sheet_bullets || [])
      .map(
        (b) => `
        <li class="flex items-start gap-2.5 bg-[#070A14]/80 border border-slate-800 rounded-lg px-3 py-2">
          <span class="font-mono text-limeNeon font-bold mt-0.5">▸</span>
          <span class="text-xs sm:text-sm text-slate-200 leading-snug">${escapeHtml(b)}</span>
        </li>`
      )
      .join('');

    el.notesFormulas.innerHTML = (data.formulas_definitions || [])
      .map(
        (f) => `
        <div class="rounded-xl bg-[#070A14]/90 border border-magentaNeon/30 p-3.5 flex flex-col gap-1.5">
          <div class="font-display text-xs font-bold text-magentaNeon">${escapeHtml(f.term)}</div>
          <code class="font-mono text-xs bg-black/50 border border-slate-800 rounded px-2.5 py-1.5 text-cyanNeon break-words">${escapeHtml(f.expression_or_definition)}</code>
          <p class="text-[11px] text-slate-400 leading-snug">${escapeHtml(f.usage_note)}</p>
        </div>`
      )
      .join('');

    el.notesBento.classList.remove('hidden');
  }

  async function handleCopyMarkdown() {
    if (!state.flashNotesMarkdown) return;
    try {
      await navigator.clipboard.writeText(state.flashNotesMarkdown);
      showToast('[MARKDOWN COPIED]', 'Flash Notes copied to clipboard.', 'success');
    } catch {
      showToast('[COPY FAILED]', 'Clipboard permission denied by browser.', 'error');
    }
  }

  function handleExportMarkdown() {
    if (!state.flashNotesMarkdown) return;
    const blob = new Blob([state.flashNotesMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'neurocram-flash-notes.md';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast('[EXPORT COMPLETE]', 'Saved neurocram-flash-notes.md', 'success');
  }

  // === Module 3: EXAM HACKER & PYQ PATTERN PREDICTOR ===
  async function handleRunExamHacker() {
    el.runExamBtn.disabled = true;
    el.examEmpty.classList.add('hidden');
    el.examResults.classList.add('hidden');
    el.examResults.classList.remove('flex');
    el.examLoading.classList.remove('hidden');

    try {
      const data = await apiFetch('/api/suggest', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          exam_mode: state.examMode,
          target_exam: el.targetExamInput?.value.trim() || null,
          paper_pattern: el.paperPatternInput?.value.trim() || null,
          custom_focus: el.examFocusInput.value.trim() || null,
          pyq_predictor: true,
          api_key: getApiKey() || null,
        }),
      });

      state.examData = data;
      state.predictivePaperMarkdown = data.predictive_paper_markdown || '';
      if (el.downloadPaperBtn) {
        el.downloadPaperBtn.disabled = !state.predictivePaperMarkdown;
      }
      state.checklistDone = loadChecklistProgress(data.exam_mode);
      renderExamResults(data);
      showToast('[PYQ RADAR READY]', `Cross-mapped ${data.target_exam || data.exam_mode} predictions.`, 'success');
    } catch (err) {
      el.examEmpty.classList.remove('hidden');
      showToast('[EXAM HACKER ERROR]', err.message, 'error');
    } finally {
      el.examLoading.classList.add('hidden');
      el.runExamBtn.disabled = false;
    }
  }

  function handleDownloadSuggestivePaper() {
    if (!state.predictivePaperMarkdown) return;
    const blob = new Blob([state.predictivePaperMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'neurocram-suggestive-paper.md';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    showToast('[PAPER EXPORTED]', 'Saved neurocram-suggestive-paper.md', 'success');
  }

  function checklistStorageKey(mode) {
    return `neurocram_boss_checklist_${mode}`;
  }

  function loadChecklistProgress(mode) {
    try {
      const raw = localStorage.getItem(checklistStorageKey(mode));
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  }

  function saveChecklistProgress(mode) {
    try {
      localStorage.setItem(checklistStorageKey(mode), JSON.stringify(state.checklistDone));
    } catch {
      // ignore storage quota errors
    }
  }

  function updateChecklistProgressUI(items) {
    const total = items.length || 1;
    const doneCount = items.filter((item) => state.checklistDone[item.id]).length;
    const pct = Math.round((doneCount / total) * 100);
    el.checklistPctBadge.textContent = `${pct}% CLEARED (${doneCount}/${items.length})`;
    el.checklistProgressBar.style.width = `${pct}%`;
  }

  function renderQuestionsForTier(tier) {
    state.activeQuestionTier = tier;
    el.qtierPills.forEach((pill) => {
      pill.classList.toggle('active', pill.dataset.tier === tier);
    });

    const groups = state.examData?.probable_questions || {};
    const questions = groups[tier] || [];

    if (questions.length === 0) {
      el.examQuestionsGrid.innerHTML =
        '<p class="font-mono text-xs text-slate-500 col-span-full">No questions generated for this tier.</p>';
      return;
    }

    el.examQuestionsGrid.innerHTML = questions
      .map(
        (q, idx) => `
        <article class="rounded-xl bg-[#070A14]/90 border border-slate-800 hover:border-cyanNeon/45 transition-colors p-4 flex flex-col gap-2">
          <div class="flex items-center justify-between gap-2">
            <span class="font-mono text-[10px] px-2 py-0.5 rounded bg-cyanNeon/10 text-cyanNeon border border-cyanNeon/30">
              Q${idx + 1}
            </span>
            <span class="font-mono text-[10px] text-slate-400 truncate">${escapeHtml(q.source_ref)}</span>
          </div>
          <h4 class="text-sm font-semibold text-white leading-snug">${escapeHtml(q.question)}</h4>
          <ul class="flex flex-col gap-1 mt-1">
            ${(q.key_points || [])
              .map(
                (pt) => `
                <li class="text-xs text-slate-300 flex items-start gap-1.5">
                  <span class="text-limeNeon font-mono">•</span>
                  <span>${escapeHtml(pt)}</span>
                </li>`
              )
              .join('')}
          </ul>
        </article>`
      )
      .join('');
  }

  function renderExamResults(data) {
    el.examStrategy.textContent = data.strategy_brief || '';
    el.examModeBadge.textContent = data.target_exam || data.exam_mode || state.examMode;

    // Corpus coverage badge for Radar
    const counts = data.category_counts || {};
    if (el.radarCorpusBadge) {
      el.radarCorpusBadge.textContent = `SYLLABUS: ${counts.syllabus || 0} • PYQ: ${counts.pyq || 0} • NOTES: ${counts.notes || 0}`;
    }

    // 1. Repeated & Hot Topics (PYQ Radar)
    const repeated = data.repeated_hot_topics || [];
    if (el.radarRepeatedList) {
      el.radarRepeatedList.innerHTML = repeated.length
        ? repeated
            .map((item) => {
              const highProb = (item.probability_pct || 0) >= 75;
              const probCls = highProb
                ? 'bg-limeNeon/15 text-limeNeon border-limeNeon/40'
                : 'bg-cyanNeon/15 text-cyanNeon border-cyanNeon/40';
              return `
                <div class="rounded-lg bg-[#0B1020]/90 border border-slate-800 hover:border-magentaNeon/45 transition-colors p-3 flex flex-col gap-1.5">
                  <div class="flex flex-wrap items-center justify-between gap-1.5">
                    <span class="font-semibold text-xs sm:text-sm text-white">${escapeHtml(item.topic)}</span>
                    <div class="flex items-center gap-1.5 font-mono text-[10px]">
                      <span class="px-1.5 py-0.5 rounded bg-magentaNeon/15 text-magentaNeon border border-magentaNeon/40">[${escapeHtml(item.frequency_badge)}]</span>
                      <span class="px-1.5 py-0.5 rounded border ${probCls}">[${escapeHtml(item.probability_label)} • ${item.probability_pct}%]</span>
                    </div>
                  </div>
                  <div class="font-mono text-[10px] text-cyanNeon">${escapeHtml(item.module_name)}</div>
                  <p class="text-xs text-slate-300 leading-snug">${escapeHtml(item.gap_analysis)}</p>
                  <span class="font-mono text-[10px] text-slate-500">REF: ${escapeHtml(item.source_refs)}</span>
                </div>`;
            })
            .join('')
        : '<p class="font-mono text-xs text-slate-500">No repeated PYQ topics detected.</p>';
    }

    // 2. Module-wise Marks Distribution
    const modules = data.module_distribution || [];
    if (el.radarModuleBars) {
      el.radarModuleBars.innerHTML = modules.length
        ? modules
            .map(
              (m) => `
              <div class="rounded-lg bg-[#0B1020]/90 border border-slate-800 p-3 flex flex-col gap-1.5">
                <div class="flex items-center justify-between gap-2">
                  <span class="font-semibold text-xs text-white truncate">${escapeHtml(m.module_name)}</span>
                  <span class="font-mono text-[10px] text-limeNeon shrink-0">${m.weight_pct}% • ${escapeHtml(m.estimated_marks)}</span>
                </div>
                <div class="w-full h-2 bg-slate-900 rounded-full overflow-hidden border border-slate-800">
                  <div class="h-full bg-gradient-to-r from-cyanNeon via-limeNeon to-magentaNeon" style="width: ${Math.min(100, Math.max(4, Number(m.weight_pct) || 15))}%"></div>
                </div>
                <p class="text-[11px] text-slate-400 leading-snug">${escapeHtml(m.trend_note)}</p>
              </div>`
            )
            .join('')
        : '<p class="font-mono text-xs text-slate-500">No module distribution available.</p>';
    }

    // 3. Current-Year Predictive Question Paper
    const paper = data.predictive_paper || {};
    if (el.predictivePaperTitle) {
      el.predictivePaperTitle.textContent =
        paper.paper_title || `${data.target_exam || data.exam_mode} — Predictive Question Paper`;
    }
    if (el.predictivePaperMeta) {
      el.predictivePaperMeta.textContent = `${paper.total_marks || 'Full Marks'} • ${paper.duration || 'Standard Duration'}`;
    }
    if (el.predictivePaperSections) {
      const sections = paper.sections || [];
      el.predictivePaperSections.innerHTML = sections.length
        ? sections
            .map(
              (sec) => `
              <div class="rounded-xl bg-[#0A0F1E]/90 border border-slate-800 p-4 flex flex-col gap-3">
                <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-2">
                  <h5 class="font-display text-xs sm:text-sm font-bold text-cyanNeon tracking-wide">${escapeHtml(sec.section_name)}</h5>
                  <span class="font-mono text-[10px] text-slate-400">${escapeHtml(sec.instructions)}</span>
                </div>
                <div class="flex flex-col gap-3">
                  ${(sec.questions || [])
                    .map((q) => {
                      const orAlt = (q.or_alternative || '').trim();
                      const outlines = q.answer_outline || [];
                      return `
                      <div class="rounded-lg bg-[#050812] border border-slate-800/90 hover:border-cyanNeon/40 transition-colors p-3 flex flex-col gap-2">
                        <div class="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px]">
                          <div class="flex items-center gap-1.5">
                            <span class="px-2 py-0.5 rounded bg-cyanNeon/15 text-cyanNeon border border-cyanNeon/35 font-bold">${escapeHtml(q.q_no)}</span>
                            <span class="px-2 py-0.5 rounded bg-magentaNeon/15 text-magentaNeon border border-magentaNeon/35">${q.marks}M</span>
                            <span class="text-slate-400">${escapeHtml(q.module_ref)}</span>
                          </div>
                          <span class="px-2 py-0.5 rounded bg-limeNeon/15 text-limeNeon border border-limeNeon/35">PROB: ${q.probability_pct}%</span>
                        </div>
                        <p class="text-xs sm:text-sm text-slate-100 leading-relaxed font-medium">${escapeHtml(q.question_text)}</p>
                        ${
                          orAlt
                            ? `<div class="rounded-md bg-violetNeon/10 border border-violetNeon/35 px-3 py-2 text-xs text-purple-100">
                                 <span class="font-mono text-[10px] font-bold text-magentaNeon mr-1.5">[OR]</span>
                                 <span>${escapeHtml(orAlt)}</span>
                               </div>`
                            : ''
                        }
                        ${
                          outlines.length
                            ? `<details class="text-xs text-slate-400">
                                 <summary class="font-mono text-[10px] text-cyanNeon/80 cursor-pointer hover:text-cyanNeon select-none">VIEW KEY ANSWERING OUTLINE (${outlines.length} pts)</summary>
                                 <ul class="mt-1.5 flex flex-col gap-1 pl-3 border-l border-cyanNeon/30">
                                   ${outlines.map((pt) => `<li class="text-slate-300">• ${escapeHtml(pt)}</li>`).join('')}
                                 </ul>
                               </details>`
                            : ''
                        }
                      </div>`;
                    })
                    .join('')}
                </div>
              </div>`
            )
            .join('')
        : '<p class="font-mono text-xs text-slate-500">No predictive paper sections generated.</p>';
    }

    // High-ROI Topics
    el.examRoiList.innerHTML = (data.high_roi_topics || [])
      .map(
        (t) => `
        <div class="rounded-xl bg-[#070A14]/90 border border-slate-800 p-3 flex flex-col gap-1.5">
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-sm text-white">${escapeHtml(t.topic)}</span>
            <span class="font-mono text-[10px] px-2 py-0.5 rounded bg-limeNeon/15 text-limeNeon border border-limeNeon/35 shrink-0">
              ${escapeHtml(t.weightage_estimate)}
            </span>
          </div>
          <div class="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden">
            <div class="h-full bg-gradient-to-r from-cyanNeon to-limeNeon" style="width: ${Math.min(100, Math.max(5, Number(t.roi_score) || 70))}%"></div>
          </div>
          <p class="text-xs text-slate-300 leading-snug">${escapeHtml(t.rationale)}</p>
          <span class="font-mono text-[10px] text-slate-500">REF: ${escapeHtml(t.source_ref)}</span>
        </div>`
      )
      .join('');

    // Boss Fight Checklist
    const items = data.boss_fight_checklist || [];
    el.bossChecklist.innerHTML = items
      .map((item) => {
        const checked = Boolean(state.checklistDone[item.id]);
        const priorityColor =
          item.priority === 'CRITICAL'
            ? 'text-magentaNeon border-magentaNeon/40 bg-magentaNeon/10'
            : item.priority === 'HIGH'
            ? 'text-limeNeon border-limeNeon/40 bg-limeNeon/10'
            : 'text-cyanNeon border-cyanNeon/40 bg-cyanNeon/10';

        return `
          <label class="boss-item ${checked ? 'completed' : ''} p-3 flex items-start gap-3 cursor-pointer">
            <input type="checkbox" class="boss-checkbox mt-0.5" data-item-id="${escapeHtml(item.id)}" ${checked ? 'checked' : ''} />
            <div class="flex-1 min-w-0">
              <div class="text-xs sm:text-sm ${checked ? 'line-through text-slate-400' : 'text-slate-100'} leading-snug">
                ${escapeHtml(item.task)}
              </div>
              <div class="flex flex-wrap items-center gap-2 mt-1.5 font-mono text-[10px]">
                <span class="px-1.5 py-0.2 rounded border ${priorityColor}">${escapeHtml(item.priority)}</span>
                <span class="text-slate-400">${escapeHtml(item.category)}</span>
                <span class="text-slate-500">• ~${item.estimated_mins}m</span>
              </div>
            </div>
          </label>`;
      })
      .join('');

    el.bossChecklist.querySelectorAll('.boss-checkbox').forEach((box) => {
      box.addEventListener('change', (e) => {
        const id = e.target.dataset.itemId;
        state.checklistDone[id] = e.target.checked;
        saveChecklistProgress(data.exam_mode || state.examMode);
        const parent = e.target.closest('.boss-item');
        const labelDiv = parent.querySelector('div > div');
        parent.classList.toggle('completed', e.target.checked);
        labelDiv.classList.toggle('line-through', e.target.checked);
        labelDiv.classList.toggle('text-slate-400', e.target.checked);
        labelDiv.classList.toggle('text-slate-100', !e.target.checked);
        updateChecklistProgressUI(items);
      });
    });

    updateChecklistProgressUI(items);
    renderQuestionsForTier(state.activeQuestionTier || 'two_mark');

    el.examResults.classList.remove('hidden');
    el.examResults.classList.add('flex');
  }

  // === Event Listeners ===
  function bindEvents() {
    // Upload Category Slot Pills
    el.catSlotBtns.forEach((btn) => {
      btn.addEventListener('click', () => setUploadCategory(btn.dataset.category));
    });

    // Drag & Drop Zone
    el.dropZone.addEventListener('click', () => el.pdfInput.click());
    el.dropZone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        el.pdfInput.click();
      }
    });

    el.pdfInput.addEventListener('change', (e) => {
      if (e.target.files.length > 0) handlePdfUpload(e.target.files);
    });

    ['dragenter', 'dragover'].forEach((evt) => {
      el.dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        el.dropZone.classList.add('drag-over');
      });
    });

    ['dragleave', 'drop'].forEach((evt) => {
      el.dropZone.addEventListener(evt, (e) => {
        e.preventDefault();
        el.dropZone.classList.remove('drag-over');
      });
    });

    el.dropZone.addEventListener('drop', (e) => {
      if (e.dataTransfer?.files?.length) {
        handlePdfUpload(e.dataTransfer.files);
      }
    });

    // Initialize Neural Index
    el.initIndexBtn.addEventListener('click', handleInitializeIndex);

    // Collapsible API Key
    el.apiKeyToggle.addEventListener('click', () => {
      const isHidden = el.apiKeyBody.classList.toggle('hidden');
      el.apiKeyToggle.setAttribute('aria-expanded', String(!isHidden));
      el.apiKeyChevron.style.transform = isHidden ? 'rotate(0deg)' : 'rotate(180deg)';
    });

    el.toggleKeyVis.addEventListener('click', () => {
      const isPass = el.apiKeyInput.type === 'password';
      el.apiKeyInput.type = isPass ? 'text' : 'password';
      el.toggleKeyVis.textContent = isPass ? 'HIDE' : 'EYE';
    });

    const savedKey = sessionStorage.getItem('neurocram_api_key');
    if (savedKey) el.apiKeyInput.value = savedKey;

    el.apiKeyInput.addEventListener('input', () => {
      const val = getApiKey();
      if (val) {
        sessionStorage.setItem('neurocram_api_key', val);
      } else {
        sessionStorage.removeItem('neurocram_api_key');
      }
      syncStatusUI({
        files: state.files,
        is_indexed: state.isIndexed,
        total_chunks: state.totalChunks,
        has_env_api_key: state.hasEnvKey,
      });
    });

    // Tabs
    el.tabBtns.forEach((btn) => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    // Chat
    el.chatForm.addEventListener('submit', (e) => {
      e.preventDefault();
      sendChatMessage(el.chatInput.value);
    });

    el.chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendChatMessage(el.chatInput.value);
      }
    });

    el.chatInput.addEventListener('input', () => {
      el.chatInput.style.height = 'auto';
      el.chatInput.style.height = `${Math.min(el.chatInput.scrollHeight, 144)}px`;
    });

    el.clearChatBtn.addEventListener('click', () => {
      state.chatHistory = [];
      el.chatMessages.innerHTML = '';
      appendChatMessage('assistant', 'Terminal buffer cleared. Ready for your next query.');
    });

    el.promptChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        sendChatMessage(chip.dataset.prompt);
      });
    });

    // Flash Notes
    el.generateNotesBtn.addEventListener('click', handleGenerateNotes);
    el.copyMdBtn.addEventListener('click', handleCopyMarkdown);
    el.exportMdBtn.addEventListener('click', handleExportMarkdown);

    // Exam Hacker & PYQ Predictor
    const modePresets = {
      'MAKAUT / Semester': {
        target: 'MAKAUT Sem Exam 2026',
        pattern: 'Module-wise weightage, 2-mark MCQs/short, 5-mark & 10-mark long questions with OR choices',
      },
      'GATE CSE': {
        target: 'GATE CSE 2027',
        pattern: '1-mark & 2-mark MCQ/MSQ/NAT numerical traps, core theory, algorithm complexity & edge cases',
      },
      'Rapid Night-Before Cram': {
        target: 'Night-Before Final Cram',
        pattern: 'High-ROI 80/20 Pareto questions, guaranteed short definitions & scoring long templates',
      },
    };

    el.modePills.forEach((pill) => {
      pill.addEventListener('click', () => {
        state.examMode = pill.dataset.mode;
        el.modePills.forEach((p) => p.classList.toggle('active', p === pill));
        const preset = modePresets[state.examMode];
        if (preset) {
          if (el.targetExamInput) el.targetExamInput.value = preset.target;
          if (el.paperPatternInput) el.paperPatternInput.value = preset.pattern;
        }
      });
    });

    el.runExamBtn.addEventListener('click', handleRunExamHacker);
    if (el.downloadPaperBtn) {
      el.downloadPaperBtn.addEventListener('click', handleDownloadSuggestivePaper);
    }
    if (el.downloadPaperInlineBtn) {
      el.downloadPaperInlineBtn.addEventListener('click', handleDownloadSuggestivePaper);
    }

    el.qtierPills.forEach((pill) => {
      pill.addEventListener('click', () => renderQuestionsForTier(pill.dataset.tier));
    });
  }

  // === Init ===
  bindEvents();
  refreshHealth();
})();
