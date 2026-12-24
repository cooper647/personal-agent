/* global EventSource, fetch */
const state = {
  config: null,
  dashboard: null,
  view: 'home',
  taskId: null,
  task: null,
  tasks: [],
  skills: [],
  docs: [],
  usage: null,
  me: null,
  teamUsers: [],
  teamKey: '',
  scenes: [],
  editingScene: null,
  canvasLayout: null,
  canvasData: null,
  chatSessions: [],
  chatSessionId: null,
  chatMessages: [],
  chatSending: false,
  profile: null,
  modelSettings: null,
  scene: 'auto',
  review: true,
  activeTab: 'artifacts',
  eventSource: null,
  eventIds: new Set(),
  token: localStorage.getItem('agent-token') || '',
  tokenModalOpen: false,
  pendingKnowledgeFile: null,
  actionBusy: false,
  feedbackAdopted: true,
  toastTimer: null,
};

const FALLBACK_SCENES = [
  { id: 'office', label: '办公场景', tagline: '文档 · 演示 · 数据', description: '从一句话到可交付的 Word / PPT / Excel。主笔成稿，两位评审分别把关结构与受众。', examples: ['做一份关于新能源汽车出海的 10 页 PPT，面向海外经销商'], main_name: '办公主笔', reviewers: ['结构与内容评审', '受众与表达评审'] },
  { id: 'aigc', label: 'AIGC 短剧场景', tagline: '剧本 · 分镜 · 提示词', description: '把一个创意拆成可拍摄的剧本、分镜与生成提示词，评审关注故事张力、角色一致性和制作可行性。', examples: ['创作一部 3 分钟都市悬疑短剧的前三场分镜，主角是深夜便利店店员'], main_name: '短剧主创', reviewers: ['故事与角色评审', '制作可行性评审'] },
  { id: 'coding', label: 'Coding 场景', tagline: '需求 · 架构 · 代码', description: '从需求收敛到可运行代码与测试，评审关注正确性、安全性、可维护性与可验证性。', examples: ['用 Python 写一个带 /health 和 /tasks 接口的 FastAPI 服务，包含基础测试和 README'], main_name: '编程主笔', reviewers: ['正确性与安全评审', '可维护性与测试评审'] },
  { id: 'general', label: '通用场景', tagline: '问答 · 分析 · 整理', description: '不属于三大场景的任务会落到这里：快速分析、方案草稿、信息整理。简单任务自动跳过评审。', examples: ['比较三种个人知识管理工具的适用场景'], main_name: '通用助理', reviewers: ['逻辑与完整性评审', '可读性评审'] },
];

const STATUS_LABELS = { queued: '排队中', running: '执行中', succeeded: '已完成', failed: '失败', canceled: '已取消' };
const EVENT_LABELS = {
  'task.queued': 'TASK / 入队',
  'task.started': 'TASK / 开始',
  'task.completed': 'TASK / 完成',
  'task.failed': 'TASK / 失败',
  'task.canceled': 'TASK / 取消',
  'cancel.requested': 'TASK / 取消中',
  'route.selected': 'ROUTE / 路由',
  'knowledge.retrieved': 'RAG / 检索',
  'skills.selected': 'SKILL / 匹配',
  'plan.created': 'PLAN / 计划',
  'agent.started': 'AGENT / 开始',
  'draft.ready': 'DRAFT / 初稿',
  'review.ready': 'REVIEW / 评审',
  'review.summary': 'REVIEW / 汇总',
  'review.skipped': 'REVIEW / 跳过',
  'revision.done': 'REVISE / 修订',
  'final.ready': 'FINAL / 终稿',
  'skill.started': 'SKILL / 执行',
  'skill.finished': 'SKILL / 完成',
  'artifact.created': 'ARTIFACT / 产物',
  'warning': 'WARN / 提示',
};
const KIND_LABELS = { presentation: '演示文稿', document: '文档', spreadsheet: '表格', storyboard: '分镜', code: '代码包', markdown: '笔记', file: '文件' };
const FLOW_STEPS = [
  { num: '01', title: '路由', desc: '规则优先，TOOL 小模型兜底；手动指定随时接管。' },
  { num: '02', title: '主笔', desc: 'MAIN 档规划并产出初稿，写入共享黑板。' },
  { num: '03', title: '评审', desc: '两位 AUX 评审只看初稿，按维度独立打分。' },
  { num: '04', title: '修订', desc: '低于 8 分或存在 high 问题就修订，最多两轮。' },
  { num: '05', title: '交付', desc: '技能落盘为可下载文件，token 与决策全量留痕。' },
];

/* ---------------------------------------------------------------- utilities */
function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

function formatJson(value) {
  try { return JSON.stringify(value, null, 2); } catch { return String(value); }
}

function truncate(text, length = 240) {
  const value = String(text ?? '');
  return value.length > length ? `${value.slice(0, length)}…` : value;
}

function fmtDate(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function fmtTime(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function fmtDateShort(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' });
}

function fmtTokens(value) {
  const number = Number(value) || 0;
  if (number >= 1000000) return `${(number / 1000000).toFixed(2)}M`;
  if (number >= 1000) return `${(number / 1000).toFixed(1)}K`;
  return String(number);
}

function fmtCost(value) {
  const currency = state.config?.currency || '¥';
  const number = Number(value) || 0;
  if (number === 0) return `${currency}0`;
  if (number < 0.01) return `${currency}${number.toFixed(4)}`;
  return `${currency}${number.toFixed(2)}`;
}

function fmtSize(bytes) {
  const number = Number(bytes) || 0;
  if (number < 1024) return `${number} B`;
  if (number < 1024 * 1024) return `${(number / 1024).toFixed(1)} KB`;
  return `${(number / 1024 / 1024).toFixed(1)} MB`;
}

function statusLabel(status) { return STATUS_LABELS[status] || status || '未知'; }
function statusClass(status) { return `status-${status || 'queued'}`; }
function sceneLabel(scene) {
  if (!scene || scene === 'auto') return '自动路由';
  const found = (state.config?.scenes || FALLBACK_SCENES).find((item) => item.id === scene);
  return found ? found.label : scene;
}
function eventLabel(type) { return EVENT_LABELS[type] || type; }
function kindLabel(kind) { return KIND_LABELS[kind] || kind || '文件'; }
function tierLabel(tier) { return String(tier || 'main').toUpperCase(); }
function severityLabel(severity) { return { high: '高', medium: '中', low: '低' }[severity] || '中'; }
function routeMethodLabel(method) { return { manual: '手动指定', rule: '规则命中', llm: '模型分类', fallback: '降级路由' }[method] || method || '—'; }

function withToken(url) {
  if (!url || !state.token || !state.config?.api_token_required) return url;
  return `${url}${url.includes('?') ? '&' : '?'}token=${encodeURIComponent(state.token)}`;
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail || detail;
    } catch { /* ignore */ }
    const error = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail));
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return null;
  const contentType = response.headers.get('content-type') || '';
  return contentType.includes('application/json') ? response.json() : response.text();
}

function toast(message, type = '') {
  const element = document.getElementById('toast');
  if (!element) return;
  element.textContent = message;
  element.className = `toast show${type === 'error' ? ' error' : ''}`;
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => { element.className = 'toast'; }, 3600);
}

function handleError(error) {
  if (error?.status === 401) {
    openTokenModal();
    toast('需要访问令牌，请先设置。', 'error');
    return;
  }
  toast(error?.message || '操作失败，请稍后再试。', 'error');
}

function renderEmpty(title, description = '') {
  return `<div class="empty"><strong>${escapeHtml(title)}</strong>${escapeHtml(description)}</div>`;
}

/* ---------------------------------------------------------------- shell / routing */
function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const parts = raw.split('/').filter(Boolean);
  if (parts[0] === 'task' && parts[1]) return { view: 'task', id: parts[1] };
  if (parts[0] === 'home' || parts[0] === '') return { view: 'chat' };
  const views = ['chat', 'tasks', 'knowledge', 'settings', 'skills', 'scenes', 'canvas', 'team', 'usage'];
  return { view: views.includes(parts[0]) ? parts[0] : 'chat' };
}

function showView(view, navName = null) {
  state.view = view;
  document.querySelectorAll('.view').forEach((element) => {
    element.classList.toggle('hidden', element.id !== `view-${view}`);
  });
  const nav = navName || (view === 'task' ? 'tasks' : view);
  document.querySelectorAll('.nav-item').forEach((element) => {
    element.classList.toggle('active', element.dataset.nav === nav);
  });
  const titles = { chat: '对话', tasks: '任务账本', task: '任务详情', skills: '技能', knowledge: '资料库', usage: '成本', team: '团队', scenes: '场景', canvas: '画布', settings: '设置' };
  document.title = `${titles[view] || '对话'} · Zode-Agent`;
}

async function route() {
  const target = parseHash();
  if (target.view !== 'task') closeStream();
  if (target.view === 'task') {
    showView('task');
    window.scrollTo(0, 0);
    await loadTask(target.id);
    return;
  }
  showView(target.view);
  window.scrollTo(0, 0);
  if (target.view === 'chat') await loadChat();
  if (target.view === 'tasks') await loadTasks();
  if (target.view === 'skills') await loadSkills();
  if (target.view === 'knowledge') await loadKnowledge();
  if (target.view === 'usage') await loadUsage();
  if (target.view === 'team') await loadTeam();
  if (target.view === 'scenes') await loadScenes();
  if (target.view === 'canvas') await loadCanvas();
  if (target.view === 'settings') await loadSettings();
}

function initTheme() {
  const saved = localStorage.getItem('agent-theme');
  const theme = saved === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = theme;
  const label = document.getElementById('theme-label');
  if (label) label.textContent = theme === 'dark' ? '日间' : '夜间';
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  localStorage.setItem('agent-theme', next);
  const label = document.getElementById('theme-label');
  if (label) label.textContent = next === 'dark' ? '日间' : '夜间';
}

function renderMode() {
  const label = document.getElementById('mode-label');
  const detail = document.getElementById('mode-detail');
  if (!label || !detail) return;
  if (!state.config) {
    label.textContent = '离线';
    detail.textContent = '无法连接本地服务';
    return;
  }
  if (state.config.demo_mode) {
    label.textContent = '演示模式';
    detail.textContent = '无需 API Key · 确定性 Mock';
  } else {
    label.textContent = '真实模型';
    detail.textContent = state.config.provider;
  }
  if (state.config.api_token_required && !state.token) {
    detail.textContent = '需要访问令牌';
  }
}

async function loadMe() {
  try {
    state.me = await api('/api/me');
  } catch (error) {
    state.me = null;
    if (error?.status === 401) openTokenModal();
  }
  renderUser();
}

function renderUser() {
  const label = document.getElementById('user-label');
  if (!label) return;
  if (!state.me) {
    label.textContent = '';
    return;
  }
  const role = state.me.is_admin ? '管理员' : '成员';
  label.textContent = `当前：${state.me.name} · ${role}`;
}

async function loadConfig() {
  state.config = await api('/api/config');
  state.review = Boolean(state.config.review_default);
  const reviewToggle = document.getElementById('review-toggle');
  if (reviewToggle) reviewToggle.setAttribute('aria-pressed', state.review ? 'true' : 'false');
  const heroYear = document.getElementById('hero-year');
  if (heroYear) heroYear.textContent = String(new Date().getFullYear());
  const ledgerDate = document.getElementById('ledger-date');
  if (ledgerDate) ledgerDate.textContent = new Date().toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' });
  renderMode();
  renderSceneChips();
  renderSceneCards();
  renderFlowStrip();
  populateSceneFilter();
  const uploadBtn = document.getElementById('skill-upload-btn');
  const uploadNote = document.getElementById('skill-upload-note');
  if (uploadBtn) uploadBtn.disabled = !state.config.allow_user_skills;
  if (uploadNote && !state.config.allow_user_skills) {
    uploadNote.textContent = '用户技能执行当前关闭（AGENT_ALLOW_USER_SKILLS=false）。内置技能可正常使用；开启前请确认运行隔离。';
  }
}

/* ---------------------------------------------------------------- home */
function renderSceneChips() {
  const container = document.getElementById('scene-chips');
  if (!container) return;
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  const items = [{ id: 'auto', label: '自动路由' }, ...scenes.map((scene) => ({ id: scene.id, label: scene.label }))];
  container.innerHTML = items.map((item) => `
    <button class="chip${state.scene === item.id ? ' active' : ''}" type="button" data-chip-scene="${escapeHtml(item.id)}" aria-pressed="${state.scene === item.id}">
      ${escapeHtml(item.label)}
    </button>`).join('');
  container.querySelectorAll('[data-chip-scene]').forEach((button) => {
    button.addEventListener('click', () => {
      state.scene = button.dataset.chipScene;
      renderSceneChips();
    });
  });
}

function renderSceneCards() {
  const container = document.getElementById('scene-grid');
  if (!container) return;
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  container.innerHTML = scenes.map((scene, index) => {
    const example = (scene.examples || [])[0] || '';
    return `
      <button class="scene-card" type="button" data-card-scene="${escapeHtml(scene.id)}" data-example="${escapeHtml(example)}">
        <span class="scene-num">${escapeHtml(String(index + 1).padStart(2, '0'))} / ${escapeHtml(scene.main_name || '专家团队')}</span>
        <span class="scene-name">${escapeHtml(scene.label)}</span>
        <span class="scene-tagline">${escapeHtml(scene.tagline || '')}</span>
        <span class="scene-desc">${escapeHtml(scene.description || '')}</span>
        ${example ? `<span class="scene-example">“${escapeHtml(example)}”</span>` : ''}
      </button>`;
  }).join('');
  container.querySelectorAll('[data-card-scene]').forEach((button) => {
    button.addEventListener('click', () => {
      state.scene = button.dataset.cardScene;
      renderSceneChips();
      const prompt = document.getElementById('composer-prompt');
      if (prompt && button.dataset.example) {
        prompt.value = button.dataset.example;
        prompt.focus();
        prompt.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    });
  });
}

function renderFlowStrip() {
  const container = document.getElementById('flow-strip');
  if (!container) return;
  const threshold = Number(state.config?.review_threshold ?? 8);
  const rounds = Number(state.config?.max_review_rounds ?? 2);
  const steps = FLOW_STEPS.map((step) => (
    step.num === '04'
      ? { ...step, desc: `低于 ${threshold} 分或存在 high 问题就修订，最多 ${rounds} 轮。` }
      : step
  ));
  container.innerHTML = steps.map((step) => `
    <div class="flow-step">
      <span class="flow-num">${escapeHtml(step.num)}</span>
      <span class="flow-title">${escapeHtml(step.title)}</span>
      <span class="flow-desc">${escapeHtml(step.desc)}</span>
    </div>`).join('');
}

async function loadHome() {
  await loadDashboard();
}

async function loadDashboard() {
  state.dashboard = await api('/api/dashboard');
  renderLedger();
  renderRecentTasks();
}

function renderLedger() {
  const dashboard = state.dashboard;
  if (!dashboard) return;
  document.getElementById('ledger-tasks').textContent = String(dashboard.tasks_total || 0);
  document.getElementById('ledger-success').textContent = String(dashboard.tasks_succeeded || 0);
  document.getElementById('ledger-tokens').textContent = fmtTokens(dashboard.tokens_total);
  document.getElementById('ledger-cost').textContent = fmtCost(dashboard.cost_total);
}

function renderRecentTasks() {
  const container = document.getElementById('recent-tasks');
  if (!container) return;
  const tasks = state.dashboard?.recent_tasks || [];
  if (!tasks.length) {
    container.innerHTML = renderEmpty('还没有任务记录', '在上方写下第一件事，交给团队开始工作。');
    return;
  }
  container.innerHTML = tasks.map((task) => `
    <a class="recent-item" href="#/task/${escapeHtml(task.id)}">
      <span class="recent-date">${escapeHtml(fmtDateShort(task.created_at))}</span>
      <span class="recent-body">
        <span class="recent-title">${escapeHtml(task.title)}</span>
        <span class="recent-meta">
          <span class="scene-badge">${escapeHtml(sceneLabel(task.resolved_scene || task.scene))}</span>
          <span class="status-badge ${statusClass(task.status)}">${escapeHtml(statusLabel(task.status))}</span>
          <span>${fmtTokens(task.total_tokens)} tokens</span>
        </span>
      </span>
      <span class="recent-cost">${escapeHtml(fmtCost(task.total_cost))} →</span>
    </a>`).join('');
}

/* ---------------------------------------------------------------- task list */
function populateSceneFilter() {
  const select = document.getElementById('task-scene-filter');
  if (!select) return;
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  const current = select.value;
  select.innerHTML = `<option value="">全部场景</option>${scenes.map((scene) => `<option value="${escapeHtml(scene.id)}">${escapeHtml(scene.label)}</option>`).join('')}`;
  select.value = current;
}

async function loadTasks() {
  const params = new URLSearchParams({ limit: '100' });
  const q = document.getElementById('task-search')?.value.trim();
  const status = document.getElementById('task-status-filter')?.value;
  const scene = document.getElementById('task-scene-filter')?.value;
  if (q) params.set('q', q);
  if (status) params.set('status', status);
  if (scene) params.set('scene', scene);
  state.tasks = await api(`/api/tasks?${params.toString()}`);
  renderTasks();
}

function renderTasks() {
  const container = document.getElementById('task-list');
  if (!container) return;
  const count = document.getElementById('tasks-count');
  if (count) count.textContent = String(state.tasks.length);
  if (!state.tasks.length) {
    container.innerHTML = renderEmpty('没有符合条件的任务', '换一个关键词或筛选条件，或者回到工作台新建任务。');
    return;
  }
  container.innerHTML = state.tasks.map((task) => `
    <a class="task-row" href="#/task/${escapeHtml(task.id)}">
      <span class="task-row-date">${escapeHtml(fmtDate(task.created_at))}</span>
      <span class="task-row-body">
        <span class="task-row-title">${escapeHtml(task.title)}</span>
        <span class="task-row-meta">
          <span class="scene-badge">${escapeHtml(sceneLabel(task.resolved_scene || task.scene))}</span>
          <span class="status-badge ${statusClass(task.status)}">${escapeHtml(statusLabel(task.status))}</span>
          ${task.route_method ? `<span>${escapeHtml(routeMethodLabel(task.route_method))}</span>` : ''}
          ${task.quality_score != null ? `<span>质量 ${Number(task.quality_score).toFixed(1)}</span>` : ''}
        </span>
      </span>
      <span class="task-row-side">
        <span>${fmtTokens(task.total_tokens)} tokens</span>
        <span>${escapeHtml(fmtCost(task.total_cost))}</span>
      </span>
    </a>`).join('');
}

/* ---------------------------------------------------------------- task detail */
function statusBadge(status) {
  return `<span class="status-badge ${statusClass(status)}">${escapeHtml(statusLabel(status))}</span>`;
}

function sceneBadge(scene) {
  return `<span class="scene-badge">${escapeHtml(sceneLabel(scene))}</span>`;
}

function renderTaskHeader() {
  const container = document.getElementById('task-header');
  const task = state.task;
  if (!container || !task) return;
  const primary = task.artifacts?.find((item) => item.kind === 'document') || task.artifacts?.[0];
  const actions = [];
  if (primary) {
    actions.push(`<a class="primary-btn small" href="${escapeHtml(withToken(primary.download_url))}">下载主产物</a>`);
  }
  actions.push('<button class="icon-btn" type="button" data-task-action="refresh">刷新</button>');
  if (task.status === 'queued' || task.status === 'running') {
    actions.push('<button class="icon-btn danger" type="button" data-task-action="cancel">取消</button>');
  }
  if (task.status === 'succeeded' || task.status === 'failed' || task.status === 'canceled') {
    actions.push('<button class="icon-btn" type="button" data-task-action="retry">重试</button>');
    actions.push('<button class="icon-btn danger" type="button" data-task-action="delete">删除</button>');
  }
  const meta = [
    sceneBadge(task.resolved_scene || task.scene),
    statusBadge(task.status),
    task.route_method ? `<span>${escapeHtml(routeMethodLabel(task.route_method))}${task.route_confidence != null ? ` · ${Number(task.route_confidence).toFixed(2)}` : ''}</span>` : '',
    task.review_enabled ? '<span>评审闭环</span>' : '<span>跳过评审</span>',
    task.quality_score != null ? `<span>质量 ${Number(task.quality_score).toFixed(1)}</span>` : '',
    task.revision_rounds ? `<span>修订 ${task.revision_rounds} 轮</span>` : '',
    `<span>${fmtTokens(task.total_tokens)} tokens</span>`,
    `<span>${escapeHtml(fmtCost(task.total_cost))}</span>`,
    `<span>${escapeHtml(fmtDate(task.created_at))}</span>`,
  ].filter(Boolean).join('');
  container.innerHTML = `
    <div class="task-header">
      <div class="task-header-top">
        <div class="task-header-main">
          <a class="back-link" href="#/tasks">← 返回任务账本</a>
          <h1 class="task-title">${escapeHtml(task.title)}</h1>
          <div class="task-meta">${meta}</div>
          <details class="task-prompt">
            <summary>查看原始任务</summary>
            <p>${escapeHtml(task.prompt)}</p>
          </details>
          ${task.error ? `<div class="task-error">${escapeHtml(task.error)}</div>` : ''}
        </div>
        <div class="task-actions">${actions.join('')}</div>
      </div>
    </div>`;
}

function eventDetail(event) {
  const payload = event.payload || {};
  if (event.type === 'route.selected') {
    return `${routeMethodLabel(payload.method)} · ${payload.reason || ''}`;
  }
  if (event.type === 'skills.selected') {
    return (payload.skills || []).map((skill) => skill.name).join('、');
  }
  if (event.type === 'knowledge.retrieved') {
    return (payload.hits || []).map((hit) => hit.title).filter(Boolean).join('、');
  }
  if (event.type === 'review.ready') {
    const review = payload.review || {};
    return `${review.score != null ? Number(review.score).toFixed(1) : '—'} / 10 · ${review.verdict === 'pass' ? '通过' : '需修订'}`;
  }
  if (event.type === 'review.summary') {
    return payload.passed ? '达到交付阈值' : '继续修订或收尾';
  }
  if (event.type === 'artifact.created') {
    return `${kindLabel(payload.kind)} · ${fmtSize(payload.size)}`;
  }
  if (event.type === 'task.completed') {
    const artifacts = payload.artifacts || [];
    const duration = payload.duration_ms ? ` · ${(payload.duration_ms / 1000).toFixed(1)}s` : '';
    return `${artifacts.length} 个产物${duration}`;
  }
  if (event.type === 'warning' || event.type === 'task.failed') return event.message;
  if (event.type === 'task.started') return payload.demo_mode ? '演示模式 · Mock 模型' : `模型：${payload.provider || '—'}`;
  return '';
}

function renderTimeline() {
  const container = document.getElementById('task-timeline');
  if (!container || !state.task) return;
  const events = state.task.events || [];
  if (!events.length) {
    container.innerHTML = '<li class="loading-line">等待任务开始</li>';
    return;
  }
  container.innerHTML = events.map((event) => {
    const detail = eventDetail(event);
    return `
      <li class="event event-${escapeHtml(String(event.type).replace(/\./g, '-'))}">
        <span class="event-time">${escapeHtml(fmtTime(event.created_at))}</span>
        <span class="event-body">
          <span class="event-type">${escapeHtml(eventLabel(event.type))}</span>
          <div class="event-message">${escapeHtml(event.message)}</div>
          ${detail ? `<div class="event-detail">${escapeHtml(detail)}</div>` : ''}
        </span>
      </li>`;
  }).join('');
}

function renderTable(headers, rows) {
  if (!Array.isArray(headers) || !headers.length) return '';
  const safeRows = Array.isArray(rows) ? rows : [];
  return `<table class="outline-table">
    <thead><tr>${headers.map((header) => `<th>${escapeHtml(header)}</th>`).join('')}</tr></thead>
    <tbody>${safeRows.map((row) => `<tr>${(Array.isArray(row) ? row : []).map((cell) => `<td>${escapeHtml(cell)}</td>`).join('')}</tr>`).join('')}</tbody>
  </table>`;
}

function renderSections(sections, options = {}) {
  if (!Array.isArray(sections) || !sections.length) return '';
  const bulletsOnly = Boolean(options.bulletsOnly);
  return sections.map((section, index) => {
    const paragraphs = bulletsOnly ? [] : (Array.isArray(section.paragraphs) ? section.paragraphs : []);
    const bullets = Array.isArray(section.bullets) ? section.bullets : [];
    const table = section.table && section.table.headers ? renderTable(section.table.headers, section.table.rows) : '';
    return `<div class="outline-section">
      <div class="outline-heading"><span class="mono">${String(index + 1).padStart(2, '0')}</span>${escapeHtml(section.heading || '未命名章节')}</div>
      ${paragraphs.length ? `<div class="outline-paragraphs">${paragraphs.map((item) => `<p>${escapeHtml(item)}</p>`).join('')}</div>` : ''}
      ${bullets.length ? `<ul class="outline-bullets">${bullets.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
      ${table}
    </div>`;
  }).join('');
}

function renderSources() {
  const sources = state.task?.sources || [];
  if (!sources.length) return '';
  return `<div class="outline-section">
    <div class="outline-heading"><span class="mono">RAG</span>参考资料</div>
    <ul class="outline-bullets">${sources.map((source, index) => `<li>[${index + 1}] 《${escapeHtml(source.title || '资料')}》 — ${escapeHtml(truncate(source.content || '', 160))}</li>`).join('')}</ul>
  </div>`;
}

function renderOutline() {
  const container = document.getElementById('task-outline');
  const meta = document.getElementById('task-outline-meta');
  const task = state.task;
  if (!container || !task) return;
  if (meta) meta.textContent = sceneLabel(task.resolved_scene || task.scene);
  const draft = task.final_draft;
  if (!draft || typeof draft !== 'object') {
    container.innerHTML = renderEmpty('终稿尚未生成', task.status === 'failed' ? '任务执行失败，查看时间线中的错误信息。' : '主笔完成修订后，这里会展示最终结构。');
    return;
  }
  const scene = task.resolved_scene || task.scene;
  let html = '';
  if (scene === 'office' || scene === 'general') {
    html += `<h3 class="outline-title">${escapeHtml(draft.title || task.title)}</h3>`;
    if (draft.subtitle) html += `<div class="outline-subtitle">${escapeHtml(draft.subtitle)}</div>`;
    if (draft.summary) html += `<div class="outline-summary">${escapeHtml(draft.summary)}</div>`;
    if (scene === 'office' && draft.format) {
      html += `<div class="outline-tags"><span class="tag tag-accent">${escapeHtml(String(draft.format).toUpperCase())}</span>${draft.brand_color ? `<span class="tag">品牌色 ${escapeHtml(draft.brand_color)}</span>` : ''}</div>`;
    }
    html += renderSections(draft.sections, { bulletsOnly: scene === 'office' && draft.format !== 'docx' });
  } else if (scene === 'aigc') {
    html += `<h3 class="outline-title">${escapeHtml(draft.title || task.title)}</h3>`;
    if (draft.logline) html += `<div class="outline-summary">${escapeHtml(draft.logline)}</div>`;
    if (draft.theme) html += `<div class="outline-tags"><span class="tag tag-accent">${escapeHtml(draft.theme)}</span></div>`;
    if (Array.isArray(draft.characters) && draft.characters.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">CAST</span>角色</div>${renderTable(['角色', '身份', '外形锚点', '动机'], draft.characters.map((item) => [item.name, item.role, item.appearance, item.motivation]))}</div>`;
    }
    if (Array.isArray(draft.scenes) && draft.scenes.length) {
      html += draft.scenes.map((sceneItem) => `
        <div class="outline-section">
          <div class="outline-heading"><span class="mono">${escapeHtml(String(sceneItem.scene_no || '?'))}</span>${escapeHtml(sceneItem.location || '')} · ${escapeHtml(sceneItem.time || '')}</div>
          ${sceneItem.summary ? `<p class="outline-note">${escapeHtml(sceneItem.summary)}</p>` : ''}
          ${renderTable(['镜头', '时长', '画面', '台词', '运镜'], (sceneItem.shots || []).map((shot) => [shot.shot_no, shot.duration, shot.visual, shot.dialogue, shot.camera]))}
        </div>`).join('');
    }
    if (Array.isArray(draft.prompts) && draft.prompts.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">PROMPT</span>生成提示词</div><ul class="outline-bullets">${draft.prompts.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`;
    }
    if (Array.isArray(draft.production_notes) && draft.production_notes.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">NOTE</span>制作备注</div><ul class="outline-bullets">${draft.production_notes.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`;
    }
  } else if (scene === 'coding') {
    html += `<h3 class="outline-title">${escapeHtml(draft.title || task.title)}</h3>`;
    if (draft.summary) html += `<div class="outline-summary">${escapeHtml(draft.summary)}</div>`;
    if (Array.isArray(draft.stack) && draft.stack.length) {
      html += `<div class="outline-tags">${draft.stack.map((item) => `<span class="tag">${escapeHtml(item)}</span>`).join('')}</div>`;
    }
    if (Array.isArray(draft.plan) && draft.plan.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">PLAN</span>实现步骤</div><ul class="outline-bullets">${draft.plan.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`;
    }
    if (Array.isArray(draft.files) && draft.files.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">FILES</span>文件清单</div>${renderTable(['路径', '语言', '大小'], draft.files.map((file) => [file.path, file.language || '', fmtSize(new Blob([String(file.content || '')]).size)]))}</div>`;
    }
    if (draft.run_command) html += `<div class="outline-section"><div class="outline-heading"><span class="mono">RUN</span>运行命令</div><pre class="outline-code">${escapeHtml(draft.run_command)}</pre></div>`;
    if (Array.isArray(draft.tests) && draft.tests.length) {
      html += `<div class="outline-section"><div class="outline-heading"><span class="mono">TEST</span>测试关注点</div><ul class="outline-bullets">${draft.tests.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`;
    }
  }
  html += renderSources();
  container.innerHTML = html || renderEmpty('终稿为空', '模型没有返回可展示的结构。');
}

function renderTaskTabs() {
  document.querySelectorAll('#task-tabs [data-tab]').forEach((button) => {
    const active = button.dataset.tab === state.activeTab;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', active ? 'true' : 'false');
  });
}

function summarizeBlackboard(entry) {
  const value = entry.value;
  if (entry.key === 'plan' && value && Array.isArray(value.steps)) return value.steps.join(' → ');
  if (entry.key === 'sources' && Array.isArray(value)) return value.map((item) => item.title).filter(Boolean).join('、');
  if (entry.key.startsWith('review_') && value && value.reviewer) return `${value.reviewer}：${value.score ?? '—'} 分`;
  if (value && typeof value === 'object' && value.title) return `${value.title}${value.summary ? ` — ${value.summary}` : ''}`;
  if (Array.isArray(value)) return `${value.length} 项`;
  if (typeof value === 'string') return truncate(value, 240);
  return truncate(formatJson(value), 240);
}

function renderArtifacts() {
  const artifacts = state.task?.artifacts || [];
  if (!artifacts.length) return renderEmpty('还没有产物', '任务完成后，生成的文档、演示或代码包会出现在这里。');
  return artifacts.map((artifact) => `
    <div class="artifact-card">
      <div class="artifact-top">
        <div>
          <span class="artifact-kind">${escapeHtml(kindLabel(artifact.kind))}</span>
          <span class="artifact-name">${escapeHtml(artifact.name)}</span>
          <span class="artifact-meta">${fmtSize(artifact.size)} · ${escapeHtml(fmtDate(artifact.created_at))}</span>
        </div>
      </div>
      ${artifact.preview ? `<div class="artifact-preview">${escapeHtml(artifact.preview)}</div>` : ''}
      <div class="artifact-actions">
        <a class="primary-btn small" href="${escapeHtml(withToken(artifact.download_url))}">下载文件</a>
      </div>
    </div>`).join('');
}

function renderReviews() {
  const reviews = state.task?.reviews || [];
  if (!reviews.length) return renderEmpty('还没有评审记录', '评审关闭或任务尚未进入评审阶段。');
  const rounds = [...new Set(reviews.map((review) => review.round))].sort((a, b) => a - b);
  return rounds.map((round) => `
    <div class="outline-heading" style="margin-top:8px"><span class="mono">ROUND ${escapeHtml(String(round))}</span>第 ${escapeHtml(String(round))} 轮</div>
    ${reviews.filter((review) => review.round === round).map((review) => `
      <div class="review-card">
        <div class="review-head">
          <div>
            <div class="review-name">${escapeHtml(review.reviewer)}</div>
            <span class="review-role">${escapeHtml(review.role)} · ${review.verdict === 'pass' ? '通过' : '需修订'}</span>
          </div>
          <div class="review-score">${review.score != null ? Number(review.score).toFixed(1) : '—'}<small> /10</small></div>
        </div>
        ${Array.isArray(review.issues) && review.issues.length ? `<ul class="review-issues">${review.issues.map((issue) => `
          <li class="review-issue severity-${escapeHtml(issue.severity || 'medium')}">
            <span class="severity-label">${escapeHtml(severityLabel(issue.severity))}</span>${escapeHtml(issue.problem || '')}
            ${issue.fix ? `<span class="review-fix">修改建议：${escapeHtml(issue.fix)}</span>` : ''}
          </li>`).join('')}</ul>` : ''}
        ${Array.isArray(review.suggestions) && review.suggestions.length ? `<ul class="review-suggestions">${review.suggestions.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
      </div>`).join('')}`).join('');
}

function renderBlackboard() {
  const entries = state.task?.blackboard || [];
  if (!entries.length) return renderEmpty('黑板还是空的', '计划、初稿、评审意见和终稿会在这里留下版本。');
  return entries.map((entry) => `
    <div class="bb-entry">
      <div class="bb-head">
        <span class="bb-key">${escapeHtml(entry.key)}</span>
        <span class="bb-meta">v${escapeHtml(String(entry.version))} · ${escapeHtml(entry.author || 'system')}</span>
      </div>
      <div class="bb-value">${escapeHtml(summarizeBlackboard(entry))}</div>
      <details>
        <summary>展开 JSON</summary>
        <pre class="outline-code">${escapeHtml(formatJson(entry.value))}</pre>
      </details>
    </div>`).join('');
}

function renderTeam() {
  const task = state.task;
  if (!task) return '';
  const scene = task.resolved_scene || task.scene;
  const sceneInfo = (state.config?.scenes || FALLBACK_SCENES).find((item) => item.id === scene);
  const usage = task.usage || [];
  const usageByAgent = new Map();
  usage.forEach((record) => {
    const current = usageByAgent.get(record.agent) || { tokens: 0, cost: 0, calls: 0, tier: record.tier };
    current.tokens += record.total_tokens;
    current.cost += record.cost;
    current.calls += 1;
    usageByAgent.set(record.agent, current);
  });
  const agents = [];
  if (sceneInfo) {
    agents.push({ name: sceneInfo.main_name || '主笔', role: '主笔', tier: 'main' });
    (sceneInfo.reviewers || []).forEach((name) => agents.push({ name, role: '评审', tier: 'aux' }));
  }
  if (usageByAgent.has('场景路由')) agents.push({ name: '场景路由', role: '路由', tier: 'tool' });
  usageByAgent.forEach((_value, name) => {
    if (!agents.some((agent) => agent.name === name)) {
      agents.push({ name, role: '辅助', tier: usageByAgent.get(name).tier || 'aux' });
    }
  });
  if (!agents.length) return renderEmpty('还没有团队记录', '任务开始后会显示参与协作的 Agent 与 token 消耗。');
  return agents.map((agent) => {
    const stats = usageByAgent.get(agent.name) || { tokens: 0, cost: 0, calls: 0 };
    return `<div class="team-agent">
      <div>
        <div class="team-name">${escapeHtml(agent.name)}</div>
        <span class="team-role">${escapeHtml(agent.role)} · <span class="tier-chip tier-${escapeHtml(agent.tier)}">${escapeHtml(tierLabel(agent.tier))}</span></span>
      </div>
      <div class="team-stats">${fmtTokens(stats.tokens)} tokens<br>${stats.calls} 次调用<br>${escapeHtml(fmtCost(stats.cost))}</div>
    </div>`;
  }).join('');
}

function renderSide() {
  const container = document.getElementById('task-side-content');
  if (!container || !state.task) return;
  if (state.activeTab === 'artifacts') container.innerHTML = renderArtifacts();
  else if (state.activeTab === 'reviews') container.innerHTML = renderReviews();
  else if (state.activeTab === 'blackboard') container.innerHTML = renderBlackboard();
  else container.innerHTML = renderTeam();
}

function renderFeedback() {
  const task = state.task;
  const meta = document.getElementById('feedback-meta');
  const list = document.getElementById('feedback-list');
  if (!task || !list) return;
  const feedback = task.feedback || [];
  if (meta) meta.textContent = feedback.length ? `已收到 ${feedback.length} 条` : '还没有反馈';
  document.querySelectorAll('[data-feedback-adopted]').forEach((button) => {
    const adopted = button.dataset.feedbackAdopted === 'true';
    button.setAttribute('aria-pressed', String(adopted === state.feedbackAdopted));
  });
  if (!feedback.length) {
    list.innerHTML = '';
    return;
  }
  list.innerHTML = feedback.map((item) => `
    <div class="feedback-item">
      <strong>${item.adopted ? '已采纳' : '需修改'}</strong>${item.rating ? ` · ${item.rating}/5` : ''}
      <span class="mono"> · ${escapeHtml(fmtDate(item.created_at))}</span>
      ${item.comment ? `<div>${escapeHtml(item.comment)}</div>` : ''}
    </div>`).join('');
}

async function submitFeedback() {
  if (!state.taskId) return;
  const rating = Number(document.getElementById('feedback-rating')?.value || 0);
  const comment = document.getElementById('feedback-comment')?.value.trim() || '';
  try {
    await api(`/api/tasks/${encodeURIComponent(state.taskId)}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ rating, adopted: state.feedbackAdopted, comment }),
    });
    const input = document.getElementById('feedback-comment');
    if (input) input.value = '';
    toast('反馈已记录，会进入后续的质量分析。');
    await refreshTask();
  } catch (error) { handleError(error); }
}

function setStreamState(text) {
  const element = document.getElementById('task-stream-state');
  if (element) element.textContent = text;
}

function closeStream() {
  if (state.eventSource) {
    state.eventSource.close();
    state.eventSource = null;
  }
}

function connectStream(taskId, lastEventId) {
  closeStream();
  const url = withToken(`/api/tasks/${encodeURIComponent(taskId)}/events?after=${Number(lastEventId) || 0}`);
  const source = new EventSource(url);
  state.eventSource = source;
  setStreamState('实时连接中');
  source.addEventListener('task', (event) => {
    let data;
    try { data = JSON.parse(event.data); } catch { return; }
    if (!state.eventIds.has(data.id)) {
      state.eventIds.add(data.id);
      if (state.task) state.task.events.push(data);
      if (data.type === 'draft.ready' || data.type === 'revision.done') {
        if (data.payload?.title && state.task) {
          state.task.title = data.payload.title;
          renderTaskHeader();
        }
      }
      renderTimeline();
    }
    if (['task.completed', 'task.failed', 'task.canceled'].includes(data.type)) {
      setStreamState(data.type === 'task.completed' ? '已完成' : data.type === 'task.failed' ? '失败' : '已取消');
      window.setTimeout(() => refreshTask(taskId), 160);
    }
  });
  source.addEventListener('end', () => {
    source.close();
    if (state.eventSource === source) state.eventSource = null;
    setStreamState('已完成');
    refreshTask(taskId);
  });
  source.onerror = () => {
    if (source.readyState !== EventSource.CLOSED) setStreamState('连接中断，重连中');
  };
}

async function loadTask(id) {
  const changed = state.taskId !== id;
  state.taskId = id;
  if (changed) {
    state.activeTab = 'artifacts';
    state.feedbackAdopted = true;
  }
  try {
    const task = await api(`/api/tasks/${encodeURIComponent(id)}`);
    state.task = task;
    state.eventIds = new Set((task.events || []).map((event) => event.id));
    renderTaskHeader();
    renderTimeline();
    renderOutline();
    renderTaskTabs();
    renderSide();
    renderFeedback();
    const lastEvent = task.events?.length ? task.events[task.events.length - 1] : null;
    const terminalEvent = lastEvent && ['task.completed', 'task.failed', 'task.canceled'].includes(lastEvent.type);
    if (task.status === 'queued' || task.status === 'running' || !terminalEvent) {
      const last = task.events?.length ? task.events[task.events.length - 1].id : 0;
      connectStream(id, last);
    } else {
      closeStream();
      setStreamState(task.status === 'succeeded' ? '已完成' : task.status === 'failed' ? '失败' : task.status === 'canceled' ? '已取消' : '—');
    }
  } catch (error) {
    handleError(error);
    if (error?.status === 404) location.hash = '#/tasks';
  }
}

async function refreshTask(taskId = state.taskId) {
  if (!taskId || state.taskId !== taskId) return;
  await loadTask(taskId);
}

/* ---------------------------------------------------------------- team */
async function loadTeam() {
  if (!state.me) await loadMe();
  try {
    state.teamUsers = await api('/api/users');
  } catch (error) {
    state.teamUsers = [];
    if (error?.status !== 403) handleError(error);
  }
  renderTeamPage();
}

function renderTeamPage() {
  const list = document.getElementById('team-list');
  const count = document.getElementById('team-count');
  const note = document.getElementById('team-mode-note');
  const keyBox = document.getElementById('team-key');
  const createBtn = document.getElementById('team-create');
  if (!list) return;
  if (count) count.textContent = String(state.teamUsers.length);
  if (note) {
    note.textContent = state.config?.team_mode
      ? '团队模式已开启：成员用各自的 API Key 登录，任务、资料库、偏好和成本按成员隔离。'
      : '当前是本地单用户模式；创建第一个成员后自动切换为团队模式，第一个成员会成为管理员。';
  }
  if (createBtn) createBtn.disabled = !(state.me?.is_admin);
  if (keyBox) {
    if (state.teamKey) {
      keyBox.classList.remove('hidden');
      keyBox.innerHTML = `<strong>请立即保存 API Key</strong>${escapeHtml(state.teamKey)}<div style="margin-top:8px"><button class="secondary-btn small" type="button" data-team-copy>复制 Key</button></div>`;
    } else {
      keyBox.classList.add('hidden');
      keyBox.innerHTML = '';
    }
  }
  if (!state.teamUsers.length) {
    list.innerHTML = renderEmpty(
      '还没有成员',
      state.me?.is_admin
        ? '在上方创建第一个管理员，然后保存返回的 API Key。'
        : '只有管理员可以查看成员列表。',
    );
    return;
  }
  list.innerHTML = state.teamUsers.map((user) => `
    <div class="team-row">
      <div>
        <div class="team-row-name">${escapeHtml(user.name)}${state.me?.id === user.id ? ' <span class="mono" style="font-size:9px">（当前）</span>' : ''}</div>
        <div class="team-row-meta">
          <span class="tag ${user.role === 'admin' ? 'tag-accent' : ''}">${user.role === 'admin' ? '管理员' : '成员'}</span>
          <span class="status-badge ${user.enabled ? 'status-succeeded' : 'status-canceled'}">${user.enabled ? '启用' : '停用'}</span>
          <span>${user.daily_token_quota ? `每日配额 ${fmtTokens(user.daily_token_quota)}` : '配额不限'}</span>
          <span>${escapeHtml(fmtDate(user.created_at))}</span>
        </div>
      </div>
      <div class="team-row-actions">
        <button class="icon-btn" type="button" data-team-action="toggle" data-user-id="${escapeHtml(user.id)}" data-user-enabled="${user.enabled ? '1' : '0'}">${user.enabled ? '停用' : '启用'}</button>
        <button class="icon-btn" type="button" data-team-action="rotate" data-user-id="${escapeHtml(user.id)}">轮换 Key</button>
        <button class="icon-btn danger" type="button" data-team-action="delete" data-user-id="${escapeHtml(user.id)}" data-user-name="${escapeHtml(user.name)}">删除</button>
      </div>
    </div>`).join('');
}

async function createTeamUser() {
  const name = document.getElementById('team-name')?.value.trim() || '';
  if (!name) {
    toast('请填写成员姓名。', 'error');
    return;
  }
  const role = document.getElementById('team-role')?.value || 'member';
  const quota = Math.max(0, Number(document.getElementById('team-quota')?.value || 0));
  const first = state.teamUsers.length === 0;
  const button = document.getElementById('team-create');
  if (button) button.disabled = true;
  try {
    const created = await api('/api/users', {
      method: 'POST',
      body: JSON.stringify({ name, role, daily_token_quota: quota }),
    });
    state.teamKey = created.api_key;
    const nameInput = document.getElementById('team-name');
    const quotaInput = document.getElementById('team-quota');
    if (nameInput) nameInput.value = '';
    if (quotaInput) quotaInput.value = '0';
    toast(`成员 ${created.user.name} 已创建，请保存 API Key。`);
    if (first && !state.token) {
      state.token = created.api_key;
      localStorage.setItem('agent-token', state.token);
      await loadConfig();
      await loadMe();
    }
    await loadTeam();
  } catch (error) {
    handleError(error);
  } finally {
    if (button) button.disabled = false;
  }
}

async function handleTeamAction(action, button) {
  const userId = button.dataset.userId;
  if (!userId) return;
  try {
    if (action === 'toggle') {
      const enabled = button.dataset.userEnabled !== '1';
      await api(`/api/users/${encodeURIComponent(userId)}`, {
        method: 'PATCH',
        body: JSON.stringify({ enabled }),
      });
      toast(enabled ? '成员已启用。' : '成员已停用。');
      await loadTeam();
      return;
    }
    if (action === 'rotate') {
      const result = await api(`/api/users/${encodeURIComponent(userId)}/rotate-key`, { method: 'POST' });
      state.teamKey = result.api_key;
      toast('API Key 已轮换，旧 Key 立即失效。');
      renderTeamPage();
      return;
    }
    if (action === 'delete') {
      if (!window.confirm(`删除成员「${button.dataset.userName || ''}」？其任务仍会保留。`)) return;
      await api(`/api/users/${encodeURIComponent(userId)}`, { method: 'DELETE' });
      toast('成员已删除。');
      await loadTeam();
    }
  } catch (error) {
    handleError(error);
  }
}

/* ---------------------------------------------------------------- scenes */
function contractLabel(value) {
  return { office: '办公契约', aigc: 'AIGC 契约', coding: 'Coding 契约', general: '通用契约' }[value] || value || '通用契约';
}

async function loadScenes() {
  if (!state.me) await loadMe();
  try {
    state.scenes = await api('/api/scenes');
  } catch (error) {
    state.scenes = [];
    handleError(error);
  }
  try {
    state.skills = await api('/api/skills');
  } catch { /* keep the previous list */ }
  renderScenes();
  if (!state.editingScene) resetSceneForm();
}

function renderScenes() {
  const list = document.getElementById('scenes-list');
  const count = document.getElementById('scenes-count');
  if (!list) return;
  if (count) count.textContent = String(state.scenes.length);
  const canEdit = Boolean(state.me?.is_admin);
  const panel = document.querySelector('.scene-editor-panel');
  if (panel) panel.classList.toggle('hidden', !canEdit);
  if (!state.scenes.length) {
    list.innerHTML = renderEmpty('还没有场景', '内置场景应在 config/agents.yaml 中定义。');
    return;
  }
  list.innerHTML = state.scenes.map((scene) => {
    const reviewers = (scene.reviewer_specs || []).map((item) => item.name).filter(Boolean);
    return `<article class="scene-admin-card${scene.custom ? ' custom' : ''}">
      <div class="scene-admin-head">
        <div>
          <div class="scene-admin-title">${escapeHtml(scene.label)}</div>
          <span class="scene-admin-id">${escapeHtml(scene.id)} · ${escapeHtml(contractLabel(scene.contract))}</span>
        </div>
        <span class="tag ${scene.custom ? 'tag-accent' : ''}">${scene.custom ? '自定义' : '内置'}</span>
      </div>
      <div class="scene-admin-meta">
        <span class="tag">主笔：${escapeHtml(scene.main_name || '—')}</span>
        <span class="tag">评审 ${reviewers.length} 位</span>
        ${(scene.skills || []).slice(0, 4).map((skill) => `<span class="tag">${escapeHtml(skill)}</span>`).join('')}
      </div>
      <div class="scene-admin-desc">${escapeHtml(scene.description || scene.tagline || '')}</div>
      ${(scene.examples || [])[0] ? `<div class="scene-admin-example">“${escapeHtml(scene.examples[0])}”</div>` : ''}
      ${scene.custom && canEdit ? `<div class="scene-admin-actions">
        <button class="icon-btn" type="button" data-scene-action="edit" data-scene-id="${escapeHtml(scene.id)}">编辑</button>
        <button class="icon-btn danger" type="button" data-scene-action="delete" data-scene-id="${escapeHtml(scene.id)}" data-scene-label="${escapeHtml(scene.label)}">删除</button>
      </div>` : ''}
    </article>`;
  }).join('');
}

function reviewerRowHtml(reviewer = {}) {
  return `<div class="scene-reviewer-row" data-reviewer-row>
    <input type="text" data-reviewer-name placeholder="评审名称" value="${escapeHtml(reviewer.name || '')}" maxlength="120">
    <input type="text" data-reviewer-focus placeholder="关注点，如结构、事实、受众" value="${escapeHtml(reviewer.focus || '')}" maxlength="2000">
    <select data-reviewer-tier>
      <option value="aux"${(reviewer.tier || 'aux') === 'aux' ? ' selected' : ''}>AUX</option>
      <option value="main"${reviewer.tier === 'main' ? ' selected' : ''}>MAIN</option>
      <option value="tool"${reviewer.tier === 'tool' ? ' selected' : ''}>TOOL</option>
    </select>
    <button type="button" data-remove-reviewer aria-label="移除评审">×</button>
  </div>`;
}

function renderSceneReviewers(reviewers = []) {
  const container = document.getElementById('scene-reviewers');
  if (!container) return;
  const list = reviewers.length ? reviewers : [{}, {}];
  container.innerHTML = list.map((item) => reviewerRowHtml(item)).join('');
}

function renderSceneSkillChecks(selected = []) {
  const container = document.getElementById('scene-skills');
  if (!container) return;
  const set = new Set(selected);
  if (!state.skills.length) {
    container.innerHTML = '<span class="muted">技能列表尚未加载。</span>';
    return;
  }
  container.innerHTML = state.skills.map((skill) => `<label class="skill-checkbox"><input type="checkbox" value="${escapeHtml(skill.name)}"${set.has(skill.name) ? ' checked' : ''}><span>${escapeHtml(skill.name)}</span></label>`).join('');
}

function resetSceneForm() {
  state.editingScene = null;
  const set = (id, value) => { const element = document.getElementById(id); if (element) element.value = value; };
  set('scene-id', '');
  set('scene-label', '');
  set('scene-tagline', '');
  set('scene-description', '');
  set('scene-main-name', '主笔');
  set('scene-main-persona', '');
  set('scene-examples', '');
  set('scene-contract', 'general');
  set('scene-main-tier', 'main');
  set('scene-skip-review', '');
  const idInput = document.getElementById('scene-id');
  if (idInput) idInput.disabled = false;
  const eyebrow = document.getElementById('scene-form-eyebrow');
  const title = document.getElementById('scene-form-title');
  const mode = document.getElementById('scene-form-mode');
  if (eyebrow) eyebrow.textContent = 'NEW SCENE / 新场景';
  if (title) title.textContent = '新增场景';
  if (mode) mode.textContent = '新建';
  renderSceneReviewers([]);
  renderSceneSkillChecks([]);
}

function editScene(sceneId) {
  const scene = state.scenes.find((item) => item.id === sceneId);
  if (!scene) return;
  state.editingScene = scene.id;
  const set = (id, value) => { const element = document.getElementById(id); if (element) element.value = value; };
  set('scene-id', scene.id);
  set('scene-label', scene.label || '');
  set('scene-tagline', scene.tagline || '');
  set('scene-description', scene.description || '');
  set('scene-main-name', scene.main_name || '主笔');
  set('scene-main-persona', scene.main_persona || '');
  set('scene-examples', (scene.examples || []).join('\n'));
  set('scene-contract', scene.contract || 'general');
  set('scene-main-tier', scene.main_tier || 'main');
  set('scene-skip-review', scene.skip_review_below_chars == null ? '' : String(scene.skip_review_below_chars));
  const idInput = document.getElementById('scene-id');
  if (idInput) idInput.disabled = true;
  const eyebrow = document.getElementById('scene-form-eyebrow');
  const title = document.getElementById('scene-form-title');
  const mode = document.getElementById('scene-form-mode');
  if (eyebrow) eyebrow.textContent = 'EDIT SCENE / 编辑场景';
  if (title) title.textContent = `编辑：${scene.label}`;
  if (mode) mode.textContent = '编辑中';
  renderSceneReviewers(scene.reviewer_specs || []);
  renderSceneSkillChecks(scene.skills || []);
  document.querySelector('.scene-editor-panel')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function collectScenePayload() {
  const value = (id) => document.getElementById(id)?.value.trim() || '';
  const id = value('scene-id');
  const label = value('scene-label');
  const mainName = value('scene-main-name');
  if (!id) throw new Error('场景 ID 不能为空');
  if (!label) throw new Error('场景名称不能为空');
  if (!mainName) throw new Error('主笔名称不能为空');
  const reviewers = Array.from(document.querySelectorAll('#scene-reviewers [data-reviewer-row]'))
    .map((row) => ({
      name: row.querySelector('[data-reviewer-name]')?.value.trim() || '',
      focus: row.querySelector('[data-reviewer-focus]')?.value.trim() || '',
      tier: row.querySelector('[data-reviewer-tier]')?.value || 'aux',
      role: 'reviewer',
    }))
    .filter((item) => item.name);
  if (!reviewers.length) throw new Error('至少需要一位评审');
  const skills = Array.from(document.querySelectorAll('#scene-skills input[type="checkbox"]:checked'))
    .map((input) => input.value);
  const skipRaw = value('scene-skip-review');
  return {
    id,
    label,
    tagline: value('scene-tagline'),
    description: value('scene-description'),
    examples: value('scene-examples').split('\n').map((item) => item.trim()).filter(Boolean),
    main_name: mainName,
    main_persona: value('scene-main-persona'),
    main_tier: value('scene-main-tier') || 'main',
    reviewers,
    skills,
    contract: value('scene-contract') || 'general',
    skip_review_below_chars: skipRaw === '' ? null : Math.max(0, Number(skipRaw) || 0),
  };
}

async function saveScene() {
  try {
    const payload = collectScenePayload();
    if (state.editingScene) {
      const { id: _id, ...update } = payload;
      await api(`/api/scenes/${encodeURIComponent(state.editingScene)}`, {
        method: 'PATCH',
        body: JSON.stringify(update),
      });
      toast('场景已更新。');
    } else {
      await api('/api/scenes', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      toast('场景已创建，工作台会立即出现新的场景入口。');
    }
    state.editingScene = null;
    resetSceneForm();
    await loadConfig();
    await loadScenes();
  } catch (error) {
    handleError(error);
  }
}

async function deleteScene(sceneId, label) {
  if (!window.confirm(`删除自定义场景「${label || sceneId}」？`)) return;
  try {
    await api(`/api/scenes/${encodeURIComponent(sceneId)}`, { method: 'DELETE' });
    if (state.editingScene === sceneId) resetSceneForm();
    toast('场景已删除。');
    await loadConfig();
    await loadScenes();
  } catch (error) {
    handleError(error);
  }
}

/* ---------------------------------------------------------------- canvas */
const DEFAULT_CANVAS_LAYOUT = {
  columns: 12,
  widgets: [
    { type: 'ledger', span: 4 },
    { type: 'composer', span: 8 },
    { type: 'recent', span: 8 },
    { type: 'usage', span: 4 },
    { type: 'scenes', span: 6 },
    { type: 'skills', span: 3 },
    { type: 'feedback', span: 3 },
  ],
};

function canvasWidgetLedger() {
  const dashboard = state.canvasData?.dashboard || {};
  return `<div class="canvas-kpi">
    <div><span>已完成</span><strong>${Number(dashboard.tasks_succeeded || 0)}</strong></div>
    <div><span>累计任务</span><strong>${Number(dashboard.tasks_total || 0)}</strong></div>
    <div><span>累计 Token</span><strong>${fmtTokens(dashboard.tokens_total)}</strong></div>
    <div><span>估算成本</span><strong>${escapeHtml(fmtCost(dashboard.cost_total))}</strong></div>
  </div>`;
}

function canvasWidgetComposer() {
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  const options = [{ id: 'auto', label: '自动路由' }, ...scenes];
  return `<div class="canvas-composer">
    <label class="sr-only" for="canvas-prompt">任务描述</label>
    <textarea id="canvas-prompt" rows="3" placeholder="写下你要完成的事……"></textarea>
    <div class="canvas-composer-row">
      <label class="sr-only" for="canvas-scene">场景</label>
      <select id="canvas-scene">${options.map((item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.label || item.id)}</option>`).join('')}</select>
      <label class="skill-checkbox"><input id="canvas-review" type="checkbox" checked><span>评审闭环</span></label>
      <button class="primary-btn small" type="button" data-canvas-submit>交给团队</button>
    </div>
  </div>`;
}

function canvasWidgetRecent() {
  const tasks = state.canvasData?.dashboard?.recent_tasks || [];
  if (!tasks.length) return renderEmpty('还没有任务', '用上面的 composer 写一个。');
  return `<div class="canvas-list">${tasks.slice(0, 5).map((task) => `<a href="#/task/${escapeHtml(task.id)}"><span>${escapeHtml(task.title)}</span><span>${escapeHtml(statusLabel(task.status))}</span></a>`).join('')}</div>`;
}

function canvasWidgetUsage() {
  const usage = state.canvasData?.usage || {};
  const totals = usage.totals || {};
  const days = usage.by_day || [];
  const max = Math.max(...days.map((day) => day.tokens || 0), 1);
  const bars = days.map((day) => `<i style="height:${Math.max(2, ((day.tokens || 0) / max) * 100)}%" title="${escapeHtml(day.date)} · ${fmtTokens(day.tokens)}"></i>`).join('');
  return `<div class="canvas-kpi">
    <div><span>Tokens</span><strong>${fmtTokens(totals.tokens)}</strong></div>
    <div><span>成本</span><strong>${escapeHtml(fmtCost(totals.cost))}</strong></div>
  </div>
  ${days.length ? `<div class="canvas-mini-chart">${bars}</div>` : ''}`;
}

function canvasWidgetKnowledge() {
  const docs = state.canvasData?.knowledge || [];
  return `<div class="canvas-list">
    <div><span>已入库资料</span><span>${docs.length} 份</span></div>
    ${docs.slice(0, 3).map((doc) => `<div><span>${escapeHtml(doc.title)}</span><span>${doc.chunk_count || 0} 段</span></div>`).join('')}
  </div>`;
}

function canvasWidgetTeam() {
  const users = state.canvasData?.users || [];
  if (!users.length) return `<div class="muted">当前是本地单用户模式；创建成员后按成员隔离。</div>`;
  return `<div class="canvas-list">${users.slice(0, 6).map((user) => `<div><span>${escapeHtml(user.name)}</span><span>${user.role === 'admin' ? '管理员' : '成员'}${user.enabled ? '' : ' · 停用'}</span></div>`).join('')}</div>`;
}

function canvasWidgetSkills() {
  const skills = state.canvasData?.skills || [];
  const enabled = skills.filter((skill) => skill.enabled);
  return `<div class="canvas-list">
    <div><span>已启用技能</span><span>${enabled.length} / ${skills.length}</span></div>
    ${enabled.slice(0, 6).map((skill) => `<div><span>${escapeHtml(skill.name)}</span><span>${escapeHtml(skill.version || '')}</span></div>`).join('')}
  </div>`;
}

function canvasWidgetScenes() {
  const scenes = state.canvasData?.scenes || [];
  return `<div class="canvas-list">${scenes.slice(0, 8).map((scene) => `<a href="#/scenes"><span>${escapeHtml(scene.label)}</span><span>${scene.custom ? '自定义' : '内置'}</span></a>`).join('')}</div>`;
}

function canvasWidgetFeedback() {
  const dashboard = state.canvasData?.dashboard || {};
  return `<div class="canvas-kpi">
    <div><span>反馈条数</span><strong>${Number(dashboard.feedback_count || 0)}</strong></div>
    <div><span>平均评分</span><strong>${Number(dashboard.avg_rating || 0).toFixed(1)}</strong></div>
    <div><span>采纳率</span><strong>${Math.round(Number(dashboard.adopted_rate || 0) * 100)}%</strong></div>
    <div><span>资料库</span><strong>${Number(dashboard.knowledge_docs || 0)}</strong></div>
  </div>`;
}

const CANVAS_WIDGETS = {
  ledger: { label: '今日账本', render: canvasWidgetLedger },
  composer: { label: '快速 Brief', render: canvasWidgetComposer },
  recent: { label: '最近任务', render: canvasWidgetRecent },
  usage: { label: '成本走势', render: canvasWidgetUsage },
  knowledge: { label: '资料库', render: canvasWidgetKnowledge },
  team: { label: '团队', render: canvasWidgetTeam },
  skills: { label: '技能', render: canvasWidgetSkills },
  scenes: { label: '场景', render: canvasWidgetScenes },
  feedback: { label: '满意度', render: canvasWidgetFeedback },
};

async function loadCanvas() {
  if (!state.me) await loadMe();
  try {
    const [layout, dashboard, usage, knowledge, skills, scenes] = await Promise.all([
      api('/api/layout'),
      api('/api/dashboard'),
      api('/api/usage/summary?days=14'),
      api('/api/knowledge'),
      api('/api/skills'),
      api('/api/scenes'),
    ]);
    let users = [];
    try {
      users = await api('/api/users');
    } catch (error) {
      if (error?.status !== 403) handleError(error);
    }
    state.canvasLayout = layout;
    state.canvasData = { dashboard, usage, knowledge, skills, scenes, users };
    const editor = document.getElementById('canvas-layout-json');
    if (editor) editor.value = JSON.stringify(layout, null, 2);
    const status = document.getElementById('canvas-layout-state');
    if (status) status.textContent = '已保存';
    renderCanvas();
  } catch (error) {
    handleError(error);
  }
}

function renderCanvas() {
  const grid = document.getElementById('canvas-grid');
  if (!grid || !state.canvasLayout) return;
  const layout = state.canvasLayout;
  const widgets = Array.isArray(layout.widgets) ? layout.widgets : [];
  const count = document.getElementById('canvas-widget-count');
  if (count) count.textContent = String(widgets.length);
  const columns = Math.max(1, Math.min(12, Number(layout.columns) || 12));
  grid.style.setProperty('--cols', String(columns));
  if (!widgets.length) {
    grid.innerHTML = renderEmpty('画布还是空的', '在下方 JSON 里添加组件，或恢复默认。');
    return;
  }
  grid.innerHTML = widgets.map((widget) => {
    const definition = CANVAS_WIDGETS[widget.type];
    const span = Math.max(1, Math.min(12, Number(widget.span) || 6));
    return `<section class="canvas-widget" style="--span:${span}">
      <div class="canvas-widget-head">
        <span class="canvas-widget-title">${escapeHtml(definition ? definition.label : widget.type)}</span>
        <span class="mono">${escapeHtml(widget.type)}</span>
      </div>
      <div class="canvas-widget-body">${definition ? definition.render() : renderEmpty('未知组件', '检查布局 JSON 里的 type。')}</div>
    </section>`;
  }).join('');
}

async function saveCanvasLayout() {
  const editor = document.getElementById('canvas-layout-json');
  if (!editor) return;
  try {
    const layout = JSON.parse(editor.value);
    if (!layout || typeof layout !== 'object' || !Array.isArray(layout.widgets)) {
      throw new Error('布局必须包含 columns 与 widgets 数组');
    }
    const saved = await api('/api/layout', {
      method: 'PUT',
      body: JSON.stringify(layout),
    });
    state.canvasLayout = saved;
    editor.value = JSON.stringify(saved, null, 2);
    const status = document.getElementById('canvas-layout-state');
    if (status) status.textContent = '已保存';
    renderCanvas();
    toast('画布布局已保存。');
  } catch (error) {
    if (error instanceof SyntaxError) {
      toast('布局 JSON 无法解析。', 'error');
    } else {
      handleError(error);
    }
  }
}

async function resetCanvasLayout() {
  try {
    const saved = await api('/api/layout', {
      method: 'PUT',
      body: JSON.stringify(DEFAULT_CANVAS_LAYOUT),
    });
    state.canvasLayout = saved;
    const editor = document.getElementById('canvas-layout-json');
    if (editor) editor.value = JSON.stringify(saved, null, 2);
    const status = document.getElementById('canvas-layout-state');
    if (status) status.textContent = '已恢复默认';
    renderCanvas();
    toast('已恢复默认布局。');
  } catch (error) {
    handleError(error);
  }
}

async function submitCanvasTask() {
  const prompt = document.getElementById('canvas-prompt')?.value.trim() || '';
  if (prompt.length < 2) {
    toast('先写下你要完成的事。', 'error');
    return;
  }
  const scene = document.getElementById('canvas-scene')?.value || 'auto';
  const review = Boolean(document.getElementById('canvas-review')?.checked);
  try {
    const task = await api('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({ prompt, scene, params: { review, fast: false } }),
    });
    location.hash = `#/task/${task.id}`;
  } catch (error) {
    handleError(error);
  }
}

/* ---------------------------------------------------------------- chat */
function chatSceneOptions(selected) {
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  const items = [{ id: 'auto', label: '自动路由' }, ...scenes];
  return items.map((item) => `<option value="${escapeHtml(item.id)}"${item.id === selected ? ' selected' : ''}>${escapeHtml(item.label || item.id)}</option>`).join('');
}

function renderChatSceneSelect() {
  const select = document.getElementById('chat-scene');
  if (!select) return;
  const selected = state.profile?.default_scene || 'general';
  select.innerHTML = chatSceneOptions(selected);
  if (select.value !== selected) select.value = 'auto';
}

function renderChatHeader() {
  const profile = state.profile || {};
  const nameEl = document.getElementById('chat-agent-name');
  const personaEl = document.getElementById('chat-agent-persona');
  if (nameEl) nameEl.textContent = profile.agent_name || 'Zode-Agent';
  if (personaEl) personaEl.textContent = profile.agent_persona || '';
  const status = document.getElementById('chat-status');
  if (!status) return;
  if (state.config?.demo_mode) {
    status.innerHTML = '<span class="status-badge status-queued">演示模式</span><a class="text-link" href="#/settings">连接真实模型</a>';
  } else {
    status.innerHTML = `<span class="status-badge status-succeeded">已连接</span><span class="mono">${escapeHtml(state.config?.provider || '')}</span>`;
  }
}

function renderChatSessions() {
  const container = document.getElementById('chat-session-list');
  if (!container) return;
  if (!state.chatSessions.length) {
    container.innerHTML = '<div class="muted">还没有对话，点「新对话」开始。</div>';
    return;
  }
  container.innerHTML = state.chatSessions.map((session) => `
    <div class="chat-session${session.id === state.chatSessionId ? ' active' : ''}" data-chat-session="${escapeHtml(session.id)}">
      <div>
        <span class="chat-session-title">${escapeHtml(session.title || '新对话')}</span>
        <span class="chat-session-meta">${escapeHtml(fmtDate(session.updated_at))}</span>
      </div>
      <button type="button" data-chat-delete="${escapeHtml(session.id)}" aria-label="删除对话">×</button>
    </div>`).join('');
}

function formatChatContent(text) {
  if (!text) return '';
  const codeBlocks = [];
  const withPlaceholders = String(text)
    .replace(/\r\n/g, '\n')
    .replace(/```[^\n]*\n?([\s\S]*?)```/g, (_match, code) => {
      const token = `@@CODE${codeBlocks.length}@@`;
      codeBlocks.push(`<pre class="chat-code"><code>${escapeHtml(code.replace(/\n$/, ''))}</code></pre>`);
      return token;
    });
  const lines = escapeHtml(withPlaceholders).split('\n');
  let html = '';
  let list = null;
  const closeList = () => {
    if (list) {
      html += `</${list}>`;
      list = null;
    }
  };
  const inline = (line) => line
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_match, label, url) => {
      let href = url;
      if (/^\/api\/(?:chat\/artifacts|tasks)\//.test(href) && state.token) href = withToken(href);
      if (!/^(https?:\/\/|\/|#)/i.test(href)) href = '#';
      return `<a href="${href}" target="_blank" rel="noopener">${label}</a>`;
    });
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (!line) {
      closeList();
      html += '<br>';
      continue;
    }
    if (line.startsWith('@@CODE')) {
      closeList();
      html += line;
      continue;
    }
    const heading = line.match(/^(#{1,3})\s+(.*)$/);
    if (heading) {
      closeList();
      const level = heading[1].length;
      html += `<h${level}>${inline(heading[2])}</h${level}>`;
      continue;
    }
    if (line.startsWith('|')) {
      const tableLines = [line];
      while (index + 1 < lines.length && lines[index + 1].trim().startsWith('|')) {
        index += 1;
        tableLines.push(lines[index].trim());
      }
      const isSeparator = (value) => /^\|?[\s:|-]+\|?$/.test(value) && value.includes('-');
      const hasHeader = tableLines.length > 1 && isSeparator(tableLines[1]);
      const cells = (value) => value.replace(/^\|/, '').replace(/\|$/, '').split('|').map((cell) => inline(cell.trim()));
      const headerCells = cells(tableLines[0]);
      let table = '<div class="chat-table-wrap"><table class="chat-table">';
      if (hasHeader) {
        table += `<thead><tr>${headerCells.map((cell) => `<th>${cell}</th>`).join('')}</tr></thead>`;
      }
      table += '<tbody>';
      for (const row of tableLines.slice(hasHeader ? 2 : 0)) {
        if (isSeparator(row)) continue;
        table += `<tr>${cells(row).map((cell) => `<td>${cell}</td>`).join('')}</tr>`;
      }
      table += '</tbody></table></div>';
      closeList();
      html += table;
      continue;
    }
    const bullet = line.match(/^[-*]\s+(.*)$/);
    if (bullet) {
      if (list !== 'ul') {
        closeList();
        html += '<ul>';
        list = 'ul';
      }
      html += `<li>${inline(bullet[1])}</li>`;
      continue;
    }
    const numbered = line.match(/^\d+[.)]\s+(.*)$/);
    if (numbered) {
      if (list !== 'ol') {
        closeList();
        html += '<ol>';
        list = 'ol';
      }
      html += `<li>${inline(numbered[1])}</li>`;
      continue;
    }
    closeList();
    html += `<p>${inline(line)}</p>`;
  }
  closeList();
  return html.replace(/@@CODE(\d+)@@/g, (_match, index) => codeBlocks[Number(index)] || '');
}

function renderChatMessages() {
  const container = document.getElementById('chat-messages');
  if (!container) return;
  const messages = state.chatMessages || [];
  if (!messages.length) {
    const name = state.profile?.agent_name || 'Zode-Agent';
    const persona = state.profile?.agent_persona || '';
    container.innerHTML = `<div class="chat-empty">
      <h2>${escapeHtml(name)}</h2>
      <p>${escapeHtml(persona)}</p>
      <div class="chat-suggestions">
        <button type="button" data-chat-suggestion="帮我梳理一下今天的待办">帮我梳理今天的待办</button>
        <button type="button" data-chat-suggestion="把这个问题拆成可执行的步骤">拆成可执行步骤</button>
        <button type="button" data-chat-suggestion="根据资料库总结一下重点">总结资料库重点</button>
      </div>
    </div>`;
    return;
  }
  container.innerHTML = messages.map((message) => `
    <div class="chat-message ${message.role === 'user' ? 'user' : 'assistant'}">
      <span class="chat-message-role">${message.role === 'user' ? '你' : escapeHtml(state.profile?.agent_name || 'Agent')}</span>
      <div class="chat-message-content">${formatChatContent(message.content)}</div>
    </div>`).join('') + (state.chatSending ? '<div class="chat-message assistant"><span class="chat-message-role">...</span><div class="chat-message-content chat-typing">正在思考…</div></div>' : '');
  container.scrollTop = container.scrollHeight;
}

async function loadChat() {
  if (!state.me) await loadMe();
  if (!state.config) await loadConfig();
  try {
    const [sessions, profile] = await Promise.all([
      api('/api/chat/sessions'),
      api('/api/profile'),
    ]);
    state.chatSessions = sessions;
    state.profile = profile;
    if (!state.chatSessionId || !sessions.some((session) => session.id === state.chatSessionId)) {
      state.chatSessionId = sessions.length ? sessions[0].id : null;
    }
    state.chatMessages = [];
    if (state.chatSessionId) {
      const detail = await api(`/api/chat/sessions/${state.chatSessionId}`);
      state.chatMessages = detail.messages || [];
    }
    renderChatHeader();
    renderChatSceneSelect();
    renderChatSessions();
    renderChatMessages();
    document.getElementById('chat-input')?.focus();
  } catch (error) {
    handleError(error);
  }
}

async function selectChatSession(sessionId) {
  state.chatSessionId = sessionId;
  try {
    const detail = await api(`/api/chat/sessions/${encodeURIComponent(sessionId)}`);
    state.chatMessages = detail.messages || [];
    renderChatSessions();
    renderChatMessages();
  } catch (error) {
    handleError(error);
  }
}

async function newChatSession() {
  try {
    const session = await api('/api/chat/sessions', { method: 'POST', body: '{}' });
    state.chatSessions.unshift(session);
    state.chatSessionId = session.id;
    state.chatMessages = [];
    renderChatSessions();
    renderChatMessages();
    document.getElementById('chat-input')?.focus();
  } catch (error) {
    handleError(error);
  }
}

async function deleteChatSession(sessionId) {
  if (!window.confirm('删除这个对话？')) return;
  try {
    await api(`/api/chat/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE' });
    state.chatSessions = state.chatSessions.filter((session) => session.id !== sessionId);
    if (state.chatSessionId === sessionId) {
      state.chatSessionId = state.chatSessions[0]?.id || null;
      state.chatMessages = [];
      if (state.chatSessionId) {
        const detail = await api(`/api/chat/sessions/${state.chatSessionId}`);
        state.chatMessages = detail.messages || [];
      }
    }
    renderChatSessions();
    renderChatMessages();
  } catch (error) {
    handleError(error);
  }
}

async function ensureChatSession() {
  if (state.chatSessionId) return state.chatSessionId;
  const session = await api('/api/chat/sessions', { method: 'POST', body: '{}' });
  state.chatSessions.unshift(session);
  state.chatSessionId = session.id;
  renderChatSessions();
  return session.id;
}

async function sendChatMessage() {
  if (state.chatSending) return;
  const input = document.getElementById('chat-input');
  const content = input?.value.trim() || '';
  if (!content) {
    toast('先写下你想说的话。', 'error');
    input?.focus();
    return;
  }
  state.chatSending = true;
  renderChatMessages();
  try {
    const sessionId = await ensureChatSession();
    const reply = await api(`/api/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST',
      body: JSON.stringify({
        content,
        web_search: Boolean(document.getElementById('chat-web')?.checked),
        workspace: Boolean(document.getElementById('chat-workspace')?.checked),
      }),
    });
    state.chatMessages.push(...(reply.messages || []));
    state.chatSending = false;
    if (input) input.value = '';
    const existing = state.chatSessions.find((session) => session.id === sessionId);
    if (existing && reply.session) Object.assign(existing, reply.session);
    else if (reply.session) state.chatSessions.unshift(reply.session);
    state.chatSessions.sort((a, b) => String(b.updated_at).localeCompare(String(a.updated_at)));
    renderChatSessions();
    renderChatMessages();
  } catch (error) {
    state.chatSending = false;
    renderChatMessages();
    handleError(error);
  }
}

async function sendToTeamFromChat() {
  const input = document.getElementById('chat-input');
  let prompt = input?.value.trim() || '';
  if (!prompt) {
    const lastUser = [...state.chatMessages].reverse().find((message) => message.role === 'user');
    prompt = lastUser?.content || '';
  }
  if (prompt.length < 2) {
    toast('先写下要交给团队的任务。', 'error');
    return;
  }
  const scene = document.getElementById('chat-scene')?.value || 'auto';
  try {
    const task = await api('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({ prompt, scene, params: { review: true, fast: false } }),
    });
    location.hash = `#/task/${task.id}`;
  } catch (error) {
    handleError(error);
  }
}

async function uploadChatFile(file) {
  if (!file) return;
  const form = new FormData();
  form.append('file', file);
  try {
    const doc = await api('/api/knowledge/upload', { method: 'POST', body: form });
    toast(`《${doc.title}》已加入资料库，对话会优先参考它。`);
  } catch (error) {
    handleError(error);
  }
}

/* ---------------------------------------------------------------- settings */
function renderSettingsSceneOptions(selected) {
  const select = document.getElementById('settings-default-scene');
  if (!select) return;
  const scenes = state.config?.scenes || FALLBACK_SCENES;
  select.innerHTML = scenes.map((scene) => `<option value="${escapeHtml(scene.id)}"${scene.id === selected ? ' selected' : ''}>${escapeHtml(scene.label || scene.id)}</option>`).join('');
}

function renderSettingsModelStatus() {
  const status = document.getElementById('settings-model-status');
  const modeValue = document.getElementById('settings-mode-value');
  const model = state.modelSettings;
  if (!status) return;
  if (!model) {
    status.textContent = '只有管理员可以配置模型连接。';
    if (modeValue) modeValue.textContent = '—';
    return;
  }
  status.textContent = model.demo_mode
    ? `当前：演示模式（Mock）；真实模型尚未生效。`
    : `当前：真实模型（${model.provider || '已配置'}）${model.api_key_configured ? '；API Key 已配置' : '；未配置 API Key'}`;
  if (modeValue) modeValue.textContent = model.demo_mode ? 'DEMO' : 'LIVE';
}

async function loadSettings() {
  if (!state.me) await loadMe();
  if (!state.config) await loadConfig();
  try {
    const profile = await api('/api/profile');
    let model = null;
    try {
      model = await api('/api/settings/model');
    } catch (error) {
      if (error?.status !== 403) handleError(error);
    }
    state.profile = profile;
    state.modelSettings = model;
    const set = (id, value) => { const element = document.getElementById(id); if (element) element.value = value || ''; };
    set('settings-agent-name', profile.agent_name);
    set('settings-response-style', profile.response_style);
    set('settings-agent-persona', profile.agent_persona);
    set('settings-memory-text', profile.memory_text);
    set('settings-workspace-root', profile.workspace_root || '');
    renderSettingsSceneOptions(profile.default_scene || 'general');
    const sceneSelect = document.getElementById('settings-default-scene');
    if (sceneSelect) sceneSelect.value = profile.default_scene || 'general';
    if (model) {
      set('settings-base-url', model.base_url);
      set('settings-model-main', model.model_main);
      set('settings-model-aux', model.model_aux);
      set('settings-model-tool', model.model_tool);
      const modeSelect = document.getElementById('settings-demo-mode');
      if (modeSelect) modeSelect.value = model.demo_mode_raw || (model.demo_mode ? 'true' : 'auto');
    }
    renderSettingsModelStatus();
  } catch (error) {
    handleError(error);
  }
}

async function saveProfileSettings() {
  const value = (id) => document.getElementById(id)?.value.trim() || '';
  const payload = {
    agent_name: value('settings-agent-name'),
    response_style: value('settings-response-style'),
    default_scene: value('settings-default-scene') || 'general',
    agent_persona: value('settings-agent-persona'),
    memory_text: value('settings-memory-text'),
    workspace_root: value('settings-workspace-root'),
  };
  try {
    const profile = await api('/api/profile', { method: 'PUT', body: JSON.stringify(payload) });
    state.profile = profile;
    toast('Agent 设定已保存。');
    renderChatHeader();
    renderChatSceneSelect();
  } catch (error) {
    handleError(error);
  }
}

async function saveModelSettings() {
  const value = (id) => document.getElementById(id)?.value.trim() || '';
  const payload = {
    demo_mode: document.getElementById('settings-demo-mode')?.value || 'auto',
    base_url: value('settings-base-url'),
    api_key: document.getElementById('settings-api-key')?.value.trim() || '',
    model_main: value('settings-model-main'),
    model_aux: value('settings-model-aux'),
    model_tool: value('settings-model-tool'),
  };
  try {
    const model = await api('/api/settings/model', { method: 'PUT', body: JSON.stringify(payload) });
    state.modelSettings = model;
    const keyInput = document.getElementById('settings-api-key');
    if (keyInput) keyInput.value = '';
    await loadConfig();
    await loadMe();
    renderSettingsModelStatus();
    renderChatHeader();
    toast('模型配置已保存。');
  } catch (error) {
    handleError(error);
  }
}

async function testModelSettings() {
  const result = document.getElementById('settings-model-result');
  if (result) {
    result.className = 'settings-result';
    result.textContent = '正在测试连接…';
  }
  try {
    const response = await api('/api/settings/model/test', { method: 'POST' });
    if (result) {
      result.className = `settings-result ${response.ok ? 'ok' : 'error'}`;
      result.textContent = response.message;
    }
  } catch (error) {
    if (result) {
      result.className = 'settings-result error';
      result.textContent = error.message || '测试失败';
    }
  }
}

/* ---------------------------------------------------------------- actions */
async function submitTask() {
  const textarea = document.getElementById('composer-prompt');
  const button = document.getElementById('submit-task');
  const prompt = textarea?.value.trim() || '';
  if (prompt.length < 2) {
    toast('先写下你要完成的事，至少两个字。', 'error');
    textarea?.focus();
    return;
  }
  const original = button?.innerHTML;
  if (button) { button.disabled = true; button.textContent = '排队中…'; }
  try {
    const task = await api('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({ prompt, scene: state.scene, params: { review: state.review, fast: false } }),
    });
    textarea.value = '';
    location.hash = `#/task/${task.id}`;
  } catch (error) {
    handleError(error);
  } finally {
    if (button) { button.disabled = false; button.innerHTML = original; }
  }
}

async function handleTaskAction(action) {
  if (!state.taskId || state.actionBusy) return;
  state.actionBusy = true;
  try {
    if (action === 'refresh') {
      await refreshTask();
      return;
    }
    if (action === 'cancel') {
      try {
        await api(`/api/tasks/${encodeURIComponent(state.taskId)}/cancel`, { method: 'POST' });
        toast('已请求取消，当前步骤结束后停止。');
        await refreshTask();
      } catch (error) { handleError(error); }
      return;
    }
    if (action === 'retry') {
      try {
        const task = await api(`/api/tasks/${encodeURIComponent(state.taskId)}/retry`, { method: 'POST' });
        toast('已创建重试任务。');
        location.hash = `#/task/${task.id}`;
      } catch (error) { handleError(error); }
      return;
    }
    if (action === 'delete') {
      if (!window.confirm('删除这个任务及其产物？此操作不可撤销。')) return;
      try {
        await api(`/api/tasks/${encodeURIComponent(state.taskId)}`, { method: 'DELETE' });
        toast('任务已删除。');
        location.hash = '#/tasks';
      } catch (error) { handleError(error); }
    }
  } finally {
    state.actionBusy = false;
  }
}

/* ---------------------------------------------------------------- skills */
async function loadSkills() {
  state.skills = await api('/api/skills');
  renderSkills();
}

function renderSkills() {
  const container = document.getElementById('skills-grid');
  if (!container) return;
  const count = document.getElementById('skills-count');
  if (count) count.textContent = String(state.skills.filter((skill) => skill.enabled).length);
  if (!state.skills.length) {
    container.innerHTML = renderEmpty('还没有技能', '检查 app/skills/builtin 下的 SKILL.md 是否被正确扫描。');
    return;
  }
  container.innerHTML = state.skills.map((skill) => `
    <article class="skill-card${skill.enabled ? '' : ' disabled'}">
      <div class="skill-head">
        <div>
          <div class="skill-name">${escapeHtml(skill.name)}</div>
          <div class="skill-version">v${escapeHtml(skill.version || '1.0.0')}</div>
        </div>
        <button class="switch" type="button" role="switch" aria-checked="${skill.enabled ? 'true' : 'false'}" aria-label="${escapeHtml(skill.enabled ? '停用' : '启用')} ${escapeHtml(skill.name)}" data-skill-toggle="${escapeHtml(skill.id)}" data-skill-enabled="${skill.enabled ? '1' : '0'}"></button>
      </div>
      <div class="skill-desc">${escapeHtml(skill.description)}</div>
      <div class="skill-tags">${(skill.scenes || []).map((scene) => `<span class="tag">${escapeHtml(sceneLabel(scene))}</span>`).join('')}</div>
      <div class="skill-foot">
        <span class="skill-source">${skill.source === 'builtin' ? '内置技能' : '用户技能'}</span>
        <span class="skill-source">${skill.enabled ? '已启用' : '已停用'}</span>
      </div>
    </article>`).join('');
}

async function toggleSkill(id, enabled) {
  try {
    await api(`/api/skills/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled }),
    });
    toast(enabled ? '技能已启用。' : '技能已停用。');
    await loadSkills();
  } catch (error) { handleError(error); }
}

async function uploadSkill(file) {
  if (!file) return;
  if (!state.config?.allow_user_skills) {
    toast('用户技能执行当前关闭，无法上传。', 'error');
    return;
  }
  const form = new FormData();
  form.append('file', file);
  try {
    const record = await api('/api/skills/upload', { method: 'POST', body: form });
    toast(`技能 ${record.name} 已注册。`);
    await loadSkills();
  } catch (error) { handleError(error); }
}

/* ---------------------------------------------------------------- knowledge */
async function loadKnowledge() {
  state.docs = await api('/api/knowledge');
  renderDocs();
}

function renderDocs() {
  const container = document.getElementById('knowledge-docs');
  if (!container) return;
  const count = document.getElementById('knowledge-count');
  if (count) count.textContent = String(state.docs.length);
  if (!state.docs.length) {
    container.innerHTML = renderEmpty('资料库还是空的', '上传一份报告、手册或会议纪要，让 Agent 在任务中引用它。');
    return;
  }
  container.innerHTML = state.docs.map((doc) => `
    <div class="doc-row">
      <div>
        <div class="doc-title">${escapeHtml(doc.title)}</div>
        <div class="doc-meta">
          <span>${escapeHtml(doc.filename)}</span>
          <span>${fmtSize(doc.size)}</span>
          <span>${escapeHtml(String(doc.chunk_count || 0))} 段</span>
          <span>${escapeHtml(fmtDate(doc.created_at))}</span>
          ${doc.status !== 'ready' ? `<span>${escapeHtml(doc.status)}</span>` : ''}
        </div>
      </div>
      <div class="doc-actions">
        <button class="icon-btn danger" type="button" data-delete-doc="${escapeHtml(doc.id)}" data-doc-title="${escapeHtml(doc.title)}">删除</button>
      </div>
    </div>`).join('');
}

async function uploadKnowledge() {
  const input = document.getElementById('knowledge-file');
  const titleInput = document.getElementById('knowledge-title');
  const file = state.pendingKnowledgeFile || input?.files?.[0];
  if (!file) {
    toast('先选择一个文件。', 'error');
    return;
  }
  const form = new FormData();
  form.append('file', file);
  if (titleInput?.value.trim()) form.append('title', titleInput.value.trim());
  try {
    const doc = await api('/api/knowledge/upload', { method: 'POST', body: form });
    toast(`《${doc.title}》已入库，切分为 ${doc.chunk_count} 段。`);
    state.pendingKnowledgeFile = null;
    if (input) input.value = '';
    if (titleInput) titleInput.value = '';
    const label = document.querySelector('#knowledge-upload .drop-label span:nth-child(2)');
    if (label) label.textContent = '选择文件';
    await loadKnowledge();
  } catch (error) { handleError(error); }
}

async function searchKnowledge() {
  const input = document.getElementById('knowledge-search-input');
  const query = input?.value.trim();
  const container = document.getElementById('knowledge-search-results');
  if (!container) return;
  if (!query) {
    toast('输入一个问题或关键词。', 'error');
    return;
  }
  container.innerHTML = '<div class="loading-line">检索中</div>';
  try {
    const result = await api('/api/knowledge/search', { method: 'POST', body: JSON.stringify({ query, top_k: 5 }) });
    if (!result.hits?.length) {
      container.innerHTML = renderEmpty('没有命中', '换一个说法，或者先上传相关资料。');
      return;
    }
    container.innerHTML = result.hits.map((hit) => `
      <div class="search-hit">
        <div class="search-hit-head">
          <span class="search-hit-title">${escapeHtml(hit.title)}</span>
          <span class="search-hit-score">${Number(hit.score).toFixed(3)}</span>
        </div>
        <div class="search-hit-body">${escapeHtml(truncate(hit.content, 260))}</div>
      </div>`).join('');
  } catch (error) { handleError(error); }
}

/* ---------------------------------------------------------------- usage */
async function loadUsage() {
  state.usage = await api('/api/usage/summary?days=14');
  renderUsage();
}

function renderBreakdown(title, items, labeler = (key) => key) {
  if (!items?.length) return `<div class="outline-note">暂无数据。</div>`;
  const max = Math.max(...items.map((item) => item.tokens || 0), 1);
  return `<div class="breakdown">${items.map((item) => `
    <div class="breakdown-row">
      <span class="breakdown-label" title="${escapeHtml(labeler(item.key))}">${escapeHtml(labeler(item.key))}</span>
      <span class="breakdown-track"><span class="breakdown-fill" style="width:${Math.max(2, ((item.tokens || 0) / max) * 100)}%"></span></span>
      <span class="breakdown-value">${fmtTokens(item.tokens)}</span>
    </div>`).join('')}</div>`;
}

function renderUsage() {
  const container = document.getElementById('usage-content');
  if (!container) return;
  const usage = state.usage;
  if (!usage) {
    container.innerHTML = '<div class="loading-line">读取成本账本</div>';
    return;
  }
  const totals = usage.totals || {};
  const average = totals.calls ? (totals.cost || 0) / totals.calls : 0;
  const days = usage.by_day || [];
  const max = Math.max(...days.map((day) => day.tokens || 0), 1);
  const bars = days.map((day) => `
    <div class="chart-bar" style="height:${Math.max(2, ((day.tokens || 0) / max) * 100)}%" title="${escapeHtml(day.date)} · ${fmtTokens(day.tokens)} tokens · ${escapeHtml(fmtCost(day.cost))}">
      <span>${escapeHtml(day.date.slice(5))}</span>
    </div>`).join('');
  container.innerHTML = `
    <div class="page-head">
      <div>
        <p class="eyebrow">COST LEDGER / 成本账本</p>
        <h1>成本</h1>
      </div>
      <div class="page-head-stat">
        <span class="mono">TOKENS</span>
        <strong>${fmtTokens(totals.tokens)}</strong>
        <span class="mono">TRACKED</span>
      </div>
    </div>
    <p class="page-lead">每一次调用，都记在账上。</p>
    <div class="stat-grid">
      <div class="stat-card"><span class="mono">TOTAL TOKENS</span><strong class="stat-value">${fmtTokens(totals.tokens)}</strong><span class="stat-note">全部已记录模型调用</span></div>
      <div class="stat-card"><span class="mono">ESTIMATED COST</span><strong class="stat-value">${escapeHtml(fmtCost(totals.cost))}</strong><span class="stat-note">按配置单价估算</span></div>
      <div class="stat-card"><span class="mono">MODEL CALLS</span><strong class="stat-value">${totals.calls || 0}</strong><span class="stat-note">含路由、评审与修订</span></div>
      <div class="stat-card"><span class="mono">AVG / CALL</span><strong class="stat-value">${escapeHtml(fmtCost(average))}</strong><span class="stat-note">平均单次调用成本</span></div>
    </div>
    <div class="usage-grid">
      <section class="panel">
        <p class="eyebrow">DAILY / 每日 Token</p>
        <h2>用量走势</h2>
        ${days.length ? `<div class="chart">${bars}</div><div class="chart-labels"><span>${escapeHtml(days[0]?.date?.slice(5) || '')}</span><span>${escapeHtml(days[days.length - 1]?.date?.slice(5) || '')}</span></div>` : renderEmpty('暂无用量', '完成任务后，这里会出现每日用量。')}
      </section>
      <div>
        <section class="panel">
          <p class="eyebrow">BY TIER / 模型档位</p>
          <h2>模型档位</h2>
          ${renderBreakdown('tier', usage.by_tier, (key) => tierLabel(key))}
        </section>
        <section class="panel">
          <p class="eyebrow">BY SCENE / 场景域</p>
          <h2>场景</h2>
          ${renderBreakdown('scene', usage.by_scene, (key) => sceneLabel(key))}
        </section>
        <section class="panel">
          <p class="eyebrow">BY AGENT / 角色</p>
          <h2>角色</h2>
          ${renderBreakdown('agent', usage.by_agent, (key) => key)}
        </section>
      </div>
    </div>
    <section class="panel" style="margin-top:18px">
      <p class="eyebrow">RECENT / 最近调用</p>
      <h2>调用明细</h2>
      ${usage.recent?.length ? `<table class="data-table">
        <thead><tr><th>时间</th><th>角色</th><th>档位</th><th>模型</th><th class="num">Tokens</th><th class="num">成本</th></tr></thead>
        <tbody>${usage.recent.slice(0, 24).map((record) => `<tr>
          <td>${escapeHtml(fmtDate(record.created_at))}</td>
          <td>${escapeHtml(record.agent)}</td>
          <td><span class="tier-chip tier-${escapeHtml(record.tier)}">${escapeHtml(tierLabel(record.tier))}</span></td>
          <td>${escapeHtml(record.model)}</td>
          <td class="num">${fmtTokens(record.total_tokens)}</td>
          <td class="num">${escapeHtml(fmtCost(record.cost))}</td>
        </tr>`).join('')}</tbody>
      </table>` : renderEmpty('暂无调用记录', '完成第一个任务后，模型调用明细会出现在这里。')}
    </section>`;
}

/* ---------------------------------------------------------------- token modal */
function openTokenModal() {
  if (state.tokenModalOpen) return;
  const root = document.getElementById('modal-root');
  if (!root) return;
  state.tokenModalOpen = true;
  root.innerHTML = `
    <div class="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="token-modal-title">
      <div class="modal-card">
        <p class="eyebrow">ACCESS / 访问令牌</p>
        <h2 id="token-modal-title">给这台工作台上一把锁。</h2>
        <p>如果服务端设置了 <code>AGENT_API_TOKEN</code>，请在这里填入同一个令牌。令牌只保存在当前浏览器。</p>
        <label class="sr-only" for="token-input">访问令牌</label>
        <input id="token-input" type="password" autocomplete="off" placeholder="Bearer token" value="${escapeHtml(state.token)}">
        <div class="modal-actions">
          <button class="icon-btn" type="button" id="token-close">关闭</button>
          <button class="secondary-btn small" type="button" id="token-clear">清除</button>
          <button class="primary-btn small" type="button" id="token-save">保存</button>
        </div>
      </div>
    </div>`;
  const close = () => {
    state.tokenModalOpen = false;
    root.innerHTML = '';
  };
  root.querySelector('#token-close')?.addEventListener('click', close);
  root.querySelector('.modal-overlay')?.addEventListener('click', (event) => {
    if (event.target === event.currentTarget) close();
  });
  root.querySelector('#token-clear')?.addEventListener('click', async () => {
    state.token = '';
    localStorage.removeItem('agent-token');
    close();
    renderMode();
    await loadMe();
    await route();
  });
  root.querySelector('#token-save')?.addEventListener('click', async () => {
    const value = root.querySelector('#token-input')?.value.trim() || '';
    state.token = value;
    if (value) localStorage.setItem('agent-token', value);
    else localStorage.removeItem('agent-token');
    close();
    renderMode();
    toast(value ? '访问令牌已保存。' : '访问令牌已清除。');
    await loadMe();
    await route();
  });
  root.querySelector('#token-input')?.focus();
}

/* ---------------------------------------------------------------- events */
function bindEvents() {
  document.getElementById('theme-toggle')?.addEventListener('click', toggleTheme);
  document.getElementById('token-btn')?.addEventListener('click', openTokenModal);
  document.getElementById('submit-task')?.addEventListener('click', submitTask);
  document.getElementById('focus-composer')?.addEventListener('click', () => {
    const prompt = document.getElementById('composer-prompt');
    prompt?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    prompt?.focus();
  });
  document.getElementById('composer-prompt')?.addEventListener('keydown', (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
      event.preventDefault();
      submitTask();
    }
  });
  document.getElementById('review-toggle')?.addEventListener('click', () => {
    state.review = !state.review;
    const button = document.getElementById('review-toggle');
    button?.setAttribute('aria-pressed', state.review ? 'true' : 'false');
  });
  document.querySelectorAll('[data-feedback-adopted]').forEach((button) => {
    button.addEventListener('click', () => {
      state.feedbackAdopted = button.dataset.feedbackAdopted === 'true';
      renderFeedback();
    });
  });
  document.getElementById('feedback-submit')?.addEventListener('click', submitFeedback);
  document.getElementById('team-create')?.addEventListener('click', createTeamUser);
  document.getElementById('scene-form-reset')?.addEventListener('click', resetSceneForm);
  document.getElementById('scene-add-reviewer')?.addEventListener('click', () => {
    document.getElementById('scene-reviewers')?.insertAdjacentHTML('beforeend', reviewerRowHtml());
  });
  document.getElementById('scene-save')?.addEventListener('click', saveScene);
  document.getElementById('scene-reviewers')?.addEventListener('click', (event) => {
    const target = event.target;
    if (target instanceof Element && target.closest('[data-remove-reviewer]')) {
      target.closest('[data-reviewer-row]')?.remove();
    }
  });
  document.getElementById('canvas-save')?.addEventListener('click', saveCanvasLayout);
  document.getElementById('canvas-reset')?.addEventListener('click', resetCanvasLayout);
  document.getElementById('canvas-layout-json')?.addEventListener('input', () => {
    const status = document.getElementById('canvas-layout-state');
    if (status) status.textContent = '有未保存修改';
  });
  document.getElementById('chat-new')?.addEventListener('click', newChatSession);
  document.getElementById('chat-send')?.addEventListener('click', sendChatMessage);
  document.getElementById('chat-team-btn')?.addEventListener('click', sendToTeamFromChat);
  document.getElementById('chat-upload-btn')?.addEventListener('click', () => {
    document.getElementById('chat-upload-input')?.click();
  });
  document.getElementById('chat-upload-input')?.addEventListener('change', (event) => {
    uploadChatFile(event.target.files?.[0]);
    event.target.value = '';
  });
  document.getElementById('chat-input')?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendChatMessage();
    }
  });
  document.getElementById('settings-profile-save')?.addEventListener('click', saveProfileSettings);
  document.getElementById('settings-model-save')?.addEventListener('click', saveModelSettings);
  document.getElementById('settings-model-test')?.addEventListener('click', testModelSettings);
  document.getElementById('refresh-tasks')?.addEventListener('click', () => loadTasks().catch(handleError));
  document.getElementById('task-status-filter')?.addEventListener('change', () => loadTasks().catch(handleError));
  document.getElementById('task-scene-filter')?.addEventListener('change', () => loadTasks().catch(handleError));
  let searchTimer = null;
  document.getElementById('task-search')?.addEventListener('input', () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => loadTasks().catch(handleError), 280);
  });
  document.getElementById('knowledge-upload-btn')?.addEventListener('click', uploadKnowledge);
  document.getElementById('knowledge-search-btn')?.addEventListener('click', searchKnowledge);
  document.getElementById('knowledge-search-input')?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') { event.preventDefault(); searchKnowledge(); }
  });
  document.getElementById('knowledge-file')?.addEventListener('change', (event) => {
    const file = event.target.files?.[0];
    if (file) {
      state.pendingKnowledgeFile = null;
      const label = document.querySelector('#knowledge-upload .drop-label span:nth-child(2)');
      if (label) label.textContent = file.name;
    }
  });
  const drop = document.getElementById('knowledge-upload');
  ['dragenter', 'dragover'].forEach((name) => drop?.addEventListener(name, (event) => {
    event.preventDefault();
    drop.classList.add('dragover');
  }));
  ['dragleave', 'drop'].forEach((name) => drop?.addEventListener(name, (event) => {
    event.preventDefault();
    drop.classList.remove('dragover');
  }));
  drop?.addEventListener('drop', (event) => {
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      state.pendingKnowledgeFile = file;
      const label = document.querySelector('#knowledge-upload .drop-label span:nth-child(2)');
      if (label) label.textContent = file.name;
    }
  });
  document.getElementById('skill-upload-btn')?.addEventListener('click', () => {
    if (!state.config?.allow_user_skills) {
      toast('用户技能执行当前关闭，无法上传。', 'error');
      return;
    }
    document.getElementById('skill-upload-input')?.click();
  });
  document.getElementById('skill-upload-input')?.addEventListener('change', (event) => {
    uploadSkill(event.target.files?.[0]);
    event.target.value = '';
  });
  document.addEventListener('click', async (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const tab = target.closest('#task-tabs [data-tab]');
    if (tab) {
      state.activeTab = tab.dataset.tab;
      renderTaskTabs();
      renderSide();
      return;
    }
    const taskAction = target.closest('[data-task-action]');
    if (taskAction) {
      await handleTaskAction(taskAction.dataset.taskAction);
      return;
    }
    const skillSwitch = target.closest('[data-skill-toggle]');
    if (skillSwitch) {
      const enabled = skillSwitch.dataset.skillEnabled === '1';
      await toggleSkill(skillSwitch.dataset.skillToggle, !enabled);
      return;
    }
    const teamAction = target.closest('[data-team-action]');
    if (teamAction) {
      await handleTeamAction(teamAction.dataset.teamAction, teamAction);
      return;
    }
    const sceneAction = target.closest('[data-scene-action]');
    if (sceneAction) {
      if (sceneAction.dataset.sceneAction === 'edit') {
        editScene(sceneAction.dataset.sceneId);
      } else if (sceneAction.dataset.sceneAction === 'delete') {
        await deleteScene(sceneAction.dataset.sceneId, sceneAction.dataset.sceneLabel);
      }
      return;
    }
    if (target.closest('[data-canvas-submit]')) {
      await submitCanvasTask();
      return;
    }
    const chatDelete = target.closest('[data-chat-delete]');
    if (chatDelete) {
      await deleteChatSession(chatDelete.dataset.chatDelete);
      return;
    }
    const chatSession = target.closest('[data-chat-session]');
    if (chatSession) {
      await selectChatSession(chatSession.dataset.chatSession);
      return;
    }
    const chatSuggestion = target.closest('[data-chat-suggestion]');
    if (chatSuggestion) {
      const input = document.getElementById('chat-input');
      if (input) {
        input.value = chatSuggestion.dataset.chatSuggestion || '';
        input.focus();
        await sendChatMessage();
      }
      return;
    }
    const teamCopy = target.closest('[data-team-copy]');
    if (teamCopy) {
      try {
        await navigator.clipboard.writeText(state.teamKey);
        toast('API Key 已复制。');
      } catch {
        toast('复制失败，请手动选择 Key。', 'error');
      }
      return;
    }
    const deleteDoc = target.closest('[data-delete-doc]');
    if (deleteDoc) {
      if (!window.confirm(`删除《${deleteDoc.dataset.docTitle || '这份资料'}》？`)) return;
      try {
        await api(`/api/knowledge/${encodeURIComponent(deleteDoc.dataset.deleteDoc)}`, { method: 'DELETE' });
        toast('资料已删除。');
        await loadKnowledge();
      } catch (error) { handleError(error); }
    }
  });
}

async function init() {
  initTheme();
  renderFlowStrip();
  bindEvents();
  if (!location.hash) history.replaceState(null, '', '#/chat');
  try {
    await loadConfig();
  } catch (error) {
    handleError(error);
  }
  await loadMe();
  window.addEventListener('hashchange', () => { route().catch(handleError); });
  try {
    await route();
  } catch (error) {
    handleError(error);
  }
}

document.addEventListener('DOMContentLoaded', init);
