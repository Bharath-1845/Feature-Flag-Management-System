/**
 * Development of a Web-Based Application Feature Management System with Release Control Assistance
 * Production-grade runtime feature flag evaluation & release control platform.
 * Implements:
 * - Milestone 1: Project Setup, 9 Relational PostgreSQL Tables, Alembic Migrations & JWT Auth
 * - Milestone 2: Feature Flag Management CRUD & Isolated Environments (Dev, Staging, Prod)
 * - Milestone 3: Targeting Rules, User Groups, Stable SHA-256 Rollouts & Evaluation Engine
 */

// Support both direct backend connection (port 8000) and unified port access via Vite dev proxy (port 5173)
const API_BASE_URL = typeof window !== 'undefined' && (window.location.port === '5173' || window.location.port === '8000')
  ? ''
  : 'http://127.0.0.1:8000';

// Global Application State
const state = {
  view: 'dashboard',
  token: localStorage.getItem('ff_auth_token') || null,
  theme: localStorage.getItem('ff_theme') || 'dark',
  user: null,
  flags: [],
  allFlags: [],
  environments: [{ id: 1, name: 'Development', description: 'Default local environment' }],
  currentEnvId: 1,
  groups: [],
  searchQuery: '',
  statusFilter: 'all', // 'all', 'enabled', 'disabled'
  typeFilter: 'all',   // 'all', 'boolean', 'string', 'number', 'json'
  activeModal: null,   // 'login', 'createFlag', 'editFlag', 'deleteFlag', 'snippet', 'manageEnvs', 'manageGroups', 'targetingRollout'
  selectedFlag: null,
  selectedFlagRules: [],
  evalResult: null,
  backendOnline: false,
  isLoading: false,
};

function computeSimpleBucket(userId, flagKey = 'beta_dark_mode') {
  let hash = 0;
  const str = `${userId}:${flagKey}`;
  for (let i = 0; i < str.length; i++) {
    hash = (hash * 31 + str.charCodeAt(i)) >>> 0;
  }
  return hash % 100;
}

function applyTheme(theme) {
  state.theme = theme;
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('ff_theme', theme);
}

function toggleTheme() {
  const newTheme = state.theme === 'light' ? 'dark' : 'light';
  applyTheme(newTheme);
  renderApp();
}

function applyFilters() {
  state.flags = state.allFlags.filter((flag) => {
    if (state.statusFilter === 'enabled' && !flag.enabled) return false;
    if (state.statusFilter === 'disabled' && flag.enabled) return false;
    if (state.typeFilter !== 'all' && flag.type !== state.typeFilter) return false;
    if (state.searchQuery.trim()) {
      const q = state.searchQuery.trim().toLowerCase();
      const matchKey = (flag.key || '').toLowerCase().includes(q);
      const matchDesc = (flag.description || '').toLowerCase().includes(q);
      const matchTeam = (flag.owner_team || '').toLowerCase().includes(q);
      if (!matchKey && !matchDesc && !matchTeam) return false;
    }
    return true;
  });
}

// ============================================================================
// API Client Utilities
// ============================================================================

async function apiRequest(endpoint, options = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  const headers = {
    'Content-Type': 'application/json',
    ...(state.token ? { Authorization: `Bearer ${state.token}` } : {}),
    ...(options.headers || {}),
  };

  try {
    const res = await fetch(url, { ...options, headers });
    if (res.status === 401 && endpoint !== '/api/auth/login' && endpoint !== '/api/auth/register') {
      state.token = null;
      state.user = null;
      localStorage.removeItem('ff_auth_token');
      localStorage.removeItem('ff_user');
      renderApp();
      throw new Error('Unauthorized');
    }

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const errorMsg = data.detail || data.message || `Request failed with status ${res.status}`;
      throw new Error(typeof errorMsg === 'string' ? errorMsg : JSON.stringify(errorMsg));
    }
    return data;
  } catch (err) {
    console.error(`API Error on [${endpoint}]:`, err);
    throw err;
  }
}

// ============================================================================
// Authentication Services
// ============================================================================

async function checkBackendHealth() {
  try {
    const res = await fetch(`${API_BASE_URL}/health`);
    state.backendOnline = res.ok;
  } catch {
    state.backendOnline = false;
  }
}

async function fetchCurrentUser() {
  if (!state.token) return;
  try {
    const userData = await apiRequest('/api/auth/me');
    state.user = userData;
  } catch {
    state.user = null;
    state.token = null;
    localStorage.removeItem('ff_auth_token');
  }
}

async function loginUser(email, password) {
  const data = await apiRequest('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  });
  state.token = data.access_token;
  state.user = data.user || null;
  state.view = 'dashboard';
  localStorage.setItem('ff_auth_token', data.access_token);
  if (data.user) {
    localStorage.setItem('ff_user', JSON.stringify(data.user));
  }
  closeModal();
  showToast(`Welcome back, ${state.user?.name || 'Developer'}!`, 'success');
  renderApp();

  // Load environments, groups, and flags in parallel
  await Promise.all([loadEnvironments(), loadGroups(), loadFlags()]);
  renderApp();
}

async function demoLogin() {
  const data = await apiRequest('/api/auth/demo', {
    method: 'POST',
  });
  state.token = data.access_token;
  state.user = data.user || null;
  state.view = 'dashboard';
  localStorage.setItem('ff_auth_token', data.access_token);
  if (data.user) {
    localStorage.setItem('ff_user', JSON.stringify(data.user));
  }
  closeModal();
  showToast(`Welcome, ${state.user?.name || 'Administrator'}!`, 'success');
  renderApp();

  // Load in parallel
  await Promise.all([loadEnvironments(), loadGroups(), loadFlags()]);
  renderApp();
}

async function registerUser(name, email, password) {
  await apiRequest('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify({ name, email, password }),
  });
  showToast('Account created successfully! Logging you in...', 'success');
  await loginUser(email, password);
}

async function resetPasswordUser(email, newPassword) {
  return await apiRequest('/api/auth/forgot-password', {
    method: 'POST',
    body: JSON.stringify({ email, new_password: newPassword }),
  });
}

function logout() {
  state.token = null;
  state.user = null;
  localStorage.removeItem('ff_auth_token');
  localStorage.removeItem('ff_user');
  renderApp();
}

// ============================================================================
// Environments & Flags Services
// ============================================================================

async function loadEnvironments() {
  try {
    const envs = await apiRequest('/api/v1/environments');
    if (Array.isArray(envs) && envs.length > 0) {
      state.environments = envs;
      if (!state.environments.find((e) => e.id === state.currentEnvId)) {
        state.currentEnvId = envs[0].id;
      }
    }
  } catch {
    // Fallback default
  }
}

async function createEnvironmentApi(name, description) {
  try {
    const newEnv = await apiRequest('/api/v1/environments', {
      method: 'POST',
      body: JSON.stringify({ name, description }),
    });
    showToast(`Environment '${newEnv.name}' created successfully!`, 'success');
    await loadEnvironments();
    state.currentEnvId = newEnv.id;
    await loadFlags();
    renderApp();
    openModal('manageEnvs');
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function deleteEnvironmentApi(envId, envName) {
  try {
    const res = await apiRequest(`/api/v1/environments/${envId}`, {
      method: 'DELETE',
    });
    showToast(res.message || `Environment '${envName}' deleted.`, 'success');
    await loadEnvironments();
    if (state.currentEnvId === envId) {
      state.currentEnvId = state.environments[0]?.id || 1;
    }
    await loadFlags();
    renderApp();
    openModal('manageEnvs');
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function loadFlags() {
  if (!state.token) {
    state.allFlags = [];
    state.flags = [];
    state.isLoading = false;
    renderApp();
    return;
  }
  state.isLoading = true;
  renderApp();
  try {
    const flags = await apiRequest(`/api/v1/environments/${state.currentEnvId}/flags?skip=0&limit=200`);
    state.allFlags = Array.isArray(flags) ? flags : [];
    applyFilters();
  } catch (err) {
    showToast(`Failed to load flags: ${err.message}`, 'error');
  } finally {
    state.isLoading = false;
    renderApp();
  }
}

async function toggleFlagStatus(flagId, currentStatus) {
  const newStatus = !currentStatus;
  const flagInAll = state.allFlags.find((f) => f.id === flagId);
  const flagInFiltered = state.flags.find((f) => f.id === flagId);
  if (flagInAll) flagInAll.enabled = newStatus;
  if (flagInFiltered) flagInFiltered.enabled = newStatus;
  renderApp();

  try {
    const updated = await apiRequest(`/api/v1/flags/${flagId}`, {
      method: 'PUT',
      body: JSON.stringify({ enabled: newStatus }),
    });
    if (flagInAll) Object.assign(flagInAll, updated);
    if (flagInFiltered) Object.assign(flagInFiltered, updated);
    showToast(
      `Flag '${updated.key}' is now ${updated.enabled ? 'ACTIVE' : 'INACTIVE'}.`,
      'success'
    );
  } catch (err) {
    if (flagInAll) flagInAll.enabled = currentStatus;
    if (flagInFiltered) flagInFiltered.enabled = currentStatus;
    renderApp();
    showToast(`Failed to toggle flag: ${err.message}`, 'error');
  }
}

async function createFlagSubmit(flagData) {
  try {
    const newFlag = await apiRequest('/api/v1/flags', {
      method: 'POST',
      body: JSON.stringify(flagData),
    });
    showToast(`Feature flag '${newFlag.key}' created successfully!`, 'success');
    closeModal();
    if (newFlag.environment_id === state.currentEnvId) {
      state.allFlags.unshift(newFlag);
      const curEnv = state.environments.find((e) => e.id === state.currentEnvId);
      if (curEnv && typeof curEnv.flags_count === 'number') curEnv.flags_count++;
      applyFilters();
    }
    renderApp();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function updateFlagSubmit(flagId, updateData) {
  try {
    const updated = await apiRequest(`/api/v1/flags/${flagId}`, {
      method: 'PUT',
      body: JSON.stringify(updateData),
    });
    showToast(`Feature flag '${updated.key}' updated successfully!`, 'success');
    closeModal();
    const idx = state.allFlags.findIndex((f) => f.id === flagId);
    if (idx !== -1) {
      state.allFlags[idx] = updated;
    }
    applyFilters();
    renderApp();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function deleteFlagSubmit(flagId, flagKey) {
  try {
    await apiRequest(`/api/v1/flags/${flagId}`, {
      method: 'DELETE',
    });
    showToast(`Feature flag '${flagKey}' deleted.`, 'success');
    closeModal();
    state.allFlags = state.allFlags.filter((f) => f.id !== flagId);
    const curEnv = state.environments.find((e) => e.id === state.currentEnvId);
    if (curEnv && typeof curEnv.flags_count === 'number' && curEnv.flags_count > 0) curEnv.flags_count--;
    applyFilters();
    renderApp();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// ============================================================================
// Milestone 3: Targeting Rules, Rollout & Evaluation Services
// ============================================================================

async function loadFlagRules(flagId) {
  try {
    const rules = await apiRequest(`/api/v1/flags/${flagId}/rules`);
    state.selectedFlagRules = Array.isArray(rules) ? rules : [];
  } catch {
    state.selectedFlagRules = [];
  }
}

async function updateRolloutSubmit(flagId, percentage) {
  try {
    const updated = await apiRequest(`/api/v1/flags/${flagId}/rollout`, {
      method: 'PATCH',
      body: JSON.stringify({ rollout_percentage: percentage }),
    });
    const flag = state.allFlags.find((f) => f.id === flagId);
    if (flag) flag.rollout_percentage = updated.rollout_percentage;
    if (state.selectedFlag) state.selectedFlag.rollout_percentage = updated.rollout_percentage;
    showToast(`Rollout updated to ${updated.rollout_percentage}%.`, 'success');
    renderApp();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function toggleKillSwitchSubmit(flagId, currentEnabled) {
  try {
    const updated = await apiRequest(`/api/v1/flags/${flagId}/toggle`, {
      method: 'PUT',
      body: JSON.stringify({ enabled: !currentEnabled }),
    });
    const flag = state.allFlags.find((f) => f.id === flagId);
    if (flag) flag.enabled = updated.enabled;
    if (state.selectedFlag) state.selectedFlag.enabled = updated.enabled;
    showToast(`Flag kill switch set to ${updated.enabled ? 'ACTIVE' : 'OFF'}.`, 'success');
    renderApp();
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function addTargetingRuleSubmit(flagId, ruleData) {
  try {
    await apiRequest(`/api/v1/flags/${flagId}/rules`, {
      method: 'POST',
      body: JSON.stringify(ruleData),
    });
    showToast('Targeting rule added.', 'success');
    await loadFlagRules(flagId);
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function deleteTargetingRuleSubmit(ruleId, flagId) {
  try {
    await apiRequest(`/api/v1/rules/${ruleId}`, {
      method: 'DELETE',
    });
    showToast('Targeting rule removed.', 'success');
    await loadFlagRules(flagId);
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function loadGroups() {
  if (!state.token) {
    state.groups = [];
    return;
  }
  try {
    const groups = await apiRequest('/api/v1/groups');
    state.groups = Array.isArray(groups) ? groups : [];
  } catch (err) {
    console.warn('Could not load groups:', err);
    state.groups = [];
  }
}

async function createGroupApi(name, description) {
  try {
    const newGroup = await apiRequest('/api/v1/groups', {
      method: 'POST',
      body: JSON.stringify({ name, description: description || undefined }),
    });
    showToast(`User group '${newGroup.name}' created!`, 'success');
    await loadGroups();
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function addGroupMemberApi(groupId, userId) {
  try {
    await apiRequest(`/api/v1/groups/${groupId}/members`, {
      method: 'POST',
      body: JSON.stringify({ user_id: userId }),
    });
    showToast(`User '${userId}' added to group.`, 'success');
    await loadGroups();
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function deleteGroupApi(groupId, groupName) {
  try {
    await apiRequest(`/api/v1/groups/${groupId}`, {
      method: 'DELETE',
    });
    showToast(`User group '${groupName}' deleted.`, 'success');
    await loadGroups();
    renderModals();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function runLiveEvaluation(flagId, userId, customAttributes = null) {
  try {
    const payload = { user_id: userId };
    if (customAttributes && typeof customAttributes === 'object') {
      payload.custom_attributes = customAttributes;
    }
    const result = await apiRequest(`/api/v1/flags/${flagId}/evaluate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    state.evalResult = result;
    renderModals();
  } catch (err) {
    showToast(`Evaluation failed: ${err.message}`, 'error');
  }
}

// ============================================================================
// Notification System (Silent / Non-Intrusive)
// ============================================================================

const TOAST_ICONS = {
  success: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><polyline points="20 6 9 17 4 12"></polyline></svg>',
  error: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>',
  warning: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
  info: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>',
};

function getToastContainer() {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    container.setAttribute('role', 'status');
    container.setAttribute('aria-live', 'polite');
    document.body.appendChild(container);
  }
  return container;
}

function showToast(message, type = 'info') {
  const container = getToastContainer();
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  const icon = TOAST_ICONS[type] || TOAST_ICONS.info;
  toast.innerHTML = `<span class="toast-icon" style="color: var(--${type === 'success' ? 'success' : type === 'error' ? 'danger' : type === 'warning' ? 'warning' : 'primary'}); flex-shrink: 0; margin-top: 1px;">${icon}</span><span class="toast-message">${escapeHtml(message)}</span>`;
  container.appendChild(toast);

  const remove = () => {
    toast.classList.add('leaving');
    setTimeout(() => toast.remove(), 220);
  };
  toast.addEventListener('click', remove);
  setTimeout(remove, type === 'error' ? 6000 : 3800);
}

// ============================================================================
// Modal System
// ============================================================================

async function openModal(modalName, data = null) {
  state.activeModal = modalName;
  state.selectedFlag = data;
  state.evalResult = null;
  if (modalName === 'manageGroups') {
    await loadGroups();
  }
  if (modalName === 'targetingRollout' && data) {
    await Promise.all([loadFlagRules(data.id), loadGroups()]);
  }
  renderModals();
}

function closeModal() {
  state.activeModal = null;
  state.selectedFlag = null;
  state.evalResult = null;
  const backdrop = document.getElementById('modal-backdrop');
  if (backdrop) backdrop.classList.remove('open');
}

if (typeof window !== 'undefined') {
  window.openModal = openModal;
  window.closeModal = closeModal;
  window.state = state;
}

function escapeHtml(str) {
  if (typeof str !== 'string') return String(str ?? '');
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function copyToClipboard(text, elementId) {
  navigator.clipboard.writeText(text).then(() => {
    const el = document.getElementById(elementId);
    if (el) {
      const orig = el.innerHTML;
      el.innerHTML = '✓ Copied';
      setTimeout(() => (el.innerHTML = orig), 1800);
    }
    showToast(`Copied '${text}' to clipboard.`, 'info');
  });
}

// ============================================================================
// UI Renderers (Zero Slop / Linear Aesthetic)
// ============================================================================

function renderNavbar() {
  const currentEnv = state.environments.find((e) => e.id === state.currentEnvId) || state.environments[0];

  const authSection = state.user
    ? `
      <div class="user-profile-badge">
        <div class="user-avatar">${escapeHtml(state.user.name.charAt(0).toUpperCase())}</div>
        <span class="user-name">${escapeHtml(state.user.name)}</span>
        <span class="user-role-badge">${escapeHtml(state.user.role)}</span>
      </div>
      <button class="btn btn-secondary btn-sm" id="btn-logout" title="Sign Out">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
        Sign Out
      </button>
    `
    : `
      <button class="btn btn-primary btn-sm" id="btn-open-login">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"></path><polyline points="10 17 15 12 10 7"></polyline><line x1="15" y1="12" x2="3" y2="12"></line></svg>
        Sign In / Register
      </button>
    `;

  return `
    <nav class="navbar">
      <div class="nav-container">
        <div class="brand-section">
          <div class="brand-logo-icon">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"></path></svg>
          </div>
          <div class="brand-title-wrap">
            <span class="brand-title">Feature Management System</span>
            <span class="brand-subtitle">Release Control Assistance</span>
          </div>
        </div>

        <div class="nav-center"></div>

        <div class="nav-actions">
          <div class="env-selector-wrap">
            <span class="env-selector-label">Env</span>
            <!-- Smooth Animated Custom Dropdown for Environment -->
            <div class="custom-dropdown" id="env-dropdown">
              <button type="button" class="custom-dropdown-trigger env-dropdown-trigger" id="env-dropdown-trigger" aria-haspopup="listbox">
                <span id="env-dropdown-label">${escapeHtml(currentEnv ? currentEnv.name : 'Development')}</span>
                <svg class="dropdown-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="6 9 12 15 18 9"></polyline></svg>
              </button>
              <div class="custom-dropdown-menu" id="env-dropdown-menu" role="listbox">
                ${state.environments
                  .map(
                    (e) => `
                  <div class="custom-dropdown-item ${e.id === state.currentEnvId ? 'active' : ''}" data-env-id="${e.id}">
                    ${escapeHtml(e.name)}
                  </div>
                `
                  )
                  .join('')}
              </div>
            </div>
            <button class="btn btn-secondary btn-sm" id="btn-open-manage-envs" title="Manage Environments">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><path d="M2 12h20"></path><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path></svg>
              Envs
            </button>
            <button class="btn btn-secondary btn-sm" id="btn-open-manage-groups" title="Manage User Groups (Milestone 3)">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>
              Groups
            </button>
          </div>

          <button class="btn btn-secondary btn-sm theme-toggle-btn" id="btn-toggle-theme" title="Toggle Light / Dark Theme">
            ${state.theme === 'light'
              ? `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path></svg>`
              : `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line></svg>`
            }
            <span>${state.theme === 'light' ? 'Light' : 'Dark'}</span>
          </button>
          ${authSection}
        </div>
      </div>
    </nav>
  `;
}

function renderMetrics() {
  const flagsList = state.allFlags && state.allFlags.length > 0 ? state.allFlags : state.flags;
  const totalFlags = flagsList.length;
  const activeFlags = flagsList.filter((f) => f.enabled).length;
  const activeRate = totalFlags ? Math.round((activeFlags / totalFlags) * 100) : 0;
  const teams = new Set(flagsList.map((f) => f.owner_team).filter(Boolean)).size;

  return `
    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Total Flags</span>
          <div class="metric-icon-wrap">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"></path><line x1="4" y1="22" x2="4" y2="15"></line></svg>
          </div>
        </div>
        <div class="metric-value">${totalFlags}</div>
        <div class="metric-footer">In active environment (${state.environments.length} configured)</div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Active / Live</span>
          <div class="metric-icon-wrap" style="color: var(--primary);">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>
          </div>
        </div>
        <div class="metric-value" style="color: var(--primary);">${activeFlags}</div>
        <div class="metric-footer">${activeRate}% currently enabled</div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Environment</span>
          <div class="metric-icon-wrap" style="color: var(--primary);">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><path d="M2 12h20"></path><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"></path></svg>
          </div>
        </div>
        <div class="metric-value" style="font-size: 1.35rem; font-family: var(--font-sans); text-transform: capitalize;">
          ${escapeHtml(state.environments.find((e) => e.id === state.currentEnvId)?.name || 'Development')}
        </div>
        <div class="metric-footer">Schema isolation active</div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Active Teams</span>
          <div class="metric-icon-wrap" style="color: var(--primary);">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>
          </div>
        </div>
        <div class="metric-value" style="color: var(--primary);">${teams || 1}</div>
        <div class="metric-footer">Configured owners</div>
      </div>
    </div>
  `;
}

function renderToolbar() {
  const typeLabels = {
    all: 'All Types',
    boolean: 'Boolean',
    string: 'String',
    number: 'Number',
    json: 'JSON',
  };

  return `
    <div class="toolbar-card">
      <div class="toolbar-top-row">
        <div class="search-box">
          <svg class="search-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
          <input
            type="text"
            id="search-flags-input"
            class="search-input"
            placeholder="Filter flags by key, description, or owner..."
            value="${escapeHtml(state.searchQuery)}"
          />
        </div>

        <div class="filter-controls-group">
          <!-- Smooth Gliding Segmented Pill Control -->
          <div class="status-tabs" id="status-tabs-group">
            <span class="status-tab-indicator" id="status-tab-indicator"></span>
            <button type="button" class="status-tab-btn ${state.statusFilter === 'all' ? 'active' : ''}" data-filter="all">All</button>
            <button type="button" class="status-tab-btn ${state.statusFilter === 'enabled' ? 'active' : ''}" data-filter="enabled">Active</button>
            <button type="button" class="status-tab-btn ${state.statusFilter === 'disabled' ? 'active' : ''}" data-filter="disabled">Inactive</button>
          </div>

          <!-- Smooth Animated Custom Dropdown -->
          <div class="custom-dropdown" id="type-dropdown">
            <button type="button" class="custom-dropdown-trigger" id="type-dropdown-trigger" aria-haspopup="listbox">
              <span id="type-dropdown-label">${typeLabels[state.typeFilter] || 'All Types'}</span>
              <svg class="dropdown-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="6 9 12 15 18 9"></polyline></svg>
            </button>
            <div class="custom-dropdown-menu" id="type-dropdown-menu" role="listbox">
              <div class="custom-dropdown-item ${state.typeFilter === 'all' ? 'active' : ''}" data-val="all">All Types</div>
              <div class="custom-dropdown-item ${state.typeFilter === 'boolean' ? 'active' : ''}" data-val="boolean">Boolean</div>
              <div class="custom-dropdown-item ${state.typeFilter === 'string' ? 'active' : ''}" data-val="string">String</div>
              <div class="custom-dropdown-item ${state.typeFilter === 'number' ? 'active' : ''}" data-val="number">Number</div>
              <div class="custom-dropdown-item ${state.typeFilter === 'json' ? 'active' : ''}" data-val="json">JSON</div>
            </div>
          </div>

          <button id="btn-refresh-flags" class="btn btn-secondary btn-icon" title="Refresh Flags">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 4v6h-6"></path><path d="M1 20v-6h6"></path><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>
          </button>

          <button id="btn-create-flag-trigger" class="btn btn-primary">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
            Create Flag
          </button>
        </div>
      </div>
    </div>
  `;
}

function renderFlagCards() {
  if (!state.token) {
    return `
      <div class="empty-state-card">
        <div class="metric-icon-wrap" style="width: 36px; height: 36px; color: var(--text-muted);">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0 1 10 0v4"></path></svg>
        </div>
        <h2 class="empty-title">Authentication Required</h2>
        <p class="empty-desc">
          Sign in to access your project's feature flags, configure runtime targeting, and safely rollout features across environments.
        </p>
        <button class="btn btn-primary" id="btn-cta-login">
          Sign In / Register
        </button>
      </div>
    `;
  }

  if (state.isLoading && state.flags.length === 0) {
    return `
      <div class="flags-grid">
        ${Array.from({ length: 6 }).map(() => `
          <div class="skeleton-flag-card">
            <div class="skeleton-text skeleton-circle"></div>
            <div style="display: flex; flex-direction: column; gap: 0.5rem;">
              <div class="skeleton-text" style="width: 55%;"></div>
              <div class="skeleton-text" style="width: 35%;"></div>
            </div>
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <div class="skeleton-text" style="width: 44px; height: 22px;"></div>
              <div class="skeleton-text" style="width: 40px; height: 10px;"></div>
            </div>
            <div class="skeleton-text" style="width: 100%; height: 6px;"></div>
            <div style="display: flex; gap: 0.5rem;">
              <div class="skeleton-text" style="width: 70px;"></div>
              <div class="skeleton-text" style="width: 70px;"></div>
              <div class="skeleton-text" style="width: 55px;"></div>
            </div>
          </div>
        `).join('')}
      </div>
    `;
  }

  if (state.flags.length === 0) {
    return `
      <div class="empty-state-card">
        <div class="metric-icon-wrap" style="width: 36px; height: 36px; color: var(--text-muted);">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"></path><line x1="4" y1="22" x2="4" y2="15"></line></svg>
        </div>
        <h2 class="empty-title">No Flags Matching Filter</h2>
        <p class="empty-desc">
          No feature flags match the current filters in this environment. Create a new flag or clear your search term.
        </p>
        <button class="btn btn-primary" id="btn-empty-create-flag">
          + Create Flag
        </button>
      </div>
    `;
  }

  return `
    <div class="flags-grid">
      ${state.flags.map((flag) => renderSingleFlagCard(flag)).join('')}
    </div>
  `;
}

function renderSingleFlagCard(flag) {
  const valueDisplay =
    typeof flag.default_value === 'object'
      ? JSON.stringify(flag.default_value)
      : String(flag.default_value);

  const rolloutPct = flag.rollout_percentage || 0;

  return `
    <div class="flag-card visible" data-flag-id="${flag.id}">
      <div class="flag-card-header">
        <div class="flag-key-wrap">
          <div class="flag-key-row">
            <span class="flag-key-text">${escapeHtml(flag.key)}</span>
            <button class="btn btn-secondary btn-sm btn-icon btn-copy-key" id="copy-btn-${flag.id}" aria-label="Copy flag key" data-copy-key="${escapeHtml(flag.key)}" style="width: 22px; height: 22px; padding: 2px;">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>
            </button>
          </div>
          <div class="flag-badges-row">
            <span class="badge badge-${flag.type}">${flag.type}</span>
            <span class="badge ${flag.enabled ? 'badge-active' : 'badge-inactive'}">${flag.enabled ? 'Active' : 'Inactive'}</span>
            ${flag.owner_team ? `<span class="badge" style="background: rgba(255,255,255,0.06); color: var(--text-secondary);">${escapeHtml(flag.owner_team)}</span>` : ''}
          </div>
        </div>

        <label class="switch ${!flag.enabled ? 'switch-danger' : ''}" title="Instant runtime toggle (Kill switch)">
          <input
            type="checkbox"
            class="flag-status-toggle"
            data-flag-id="${flag.id}"
            data-current-status="${flag.enabled}"
            ${flag.enabled ? 'checked' : ''}
          />
          <span class="slider"></span>
        </label>
      </div>

      <div class="flag-card-body">
        <p class="flag-description">${escapeHtml(flag.description || 'No description provided.')}</p>

        <!-- Milestone 3: Rollout Progress Indicator -->
        <div class="rollout-bar-wrap">
          <div class="rollout-bar-header">
            <span>Rollout Allocation</span>
            <span style="font-weight: 600; color: ${rolloutPct > 0 ? 'var(--primary)' : 'var(--text-muted)'};">${rolloutPct}%</span>
          </div>
          <div class="rollout-bar-bg">
            <div class="rollout-bar-fill" style="width: ${rolloutPct}%;"></div>
          </div>
        </div>

        <div class="flag-meta-row">
          <span>Default:</span>
          <span class="flag-val-preview" title="${escapeHtml(valueDisplay)}">${escapeHtml(valueDisplay)}</span>
        </div>
      </div>

      <div class="flag-card-footer">
        <div class="card-actions-left">
          <button class="btn btn-secondary btn-sm btn-targeting-rollout" data-flag-id="${flag.id}">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle></svg>
            Targeting & Rollout
          </button>
        </div>

        <div class="card-actions-right">
          <button class="btn btn-secondary btn-sm btn-view-snippet" data-flag-id="${flag.id}" title="View SDK Code Snippet">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="16 18 22 12 16 6"></polyline><polyline points="8 6 2 12 8 18"></polyline></svg>
          </button>
          <button class="btn btn-secondary btn-sm btn-edit-flag" data-flag-id="${flag.id}" title="Edit Flag Settings">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
          </button>
          <button class="btn btn-danger btn-sm btn-delete-flag" data-flag-id="${flag.id}" data-flag-key="${escapeHtml(flag.key)}" title="Delete Flag">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>
          </button>
        </div>
      </div>
    </div>
  `;
}

// ============================================================================
// Modal System Renderers
// ============================================================================

function renderModals() {
  let backdrop = document.getElementById('modal-backdrop');
  if (!backdrop) {
    backdrop = document.createElement('div');
    backdrop.id = 'modal-backdrop';
    backdrop.className = 'modal-backdrop';
    backdrop.addEventListener('mousedown', (e) => {
      if (e.target === backdrop) closeModal();
    });
    document.body.appendChild(backdrop);
  }

  if (!state.activeModal) {
    backdrop.classList.remove('open');
    backdrop.innerHTML = '';
    return;
  }

  let content = '';
  switch (state.activeModal) {
    case 'login':
      content = renderLoginModal();
      break;
    case 'createFlag':
      content = renderCreateFlagModal();
      break;
    case 'editFlag':
      content = renderEditFlagModal(state.selectedFlag);
      break;
    case 'deleteFlag':
      content = renderDeleteFlagModal(state.selectedFlag);
      break;
    case 'snippet':
      content = renderSnippetModal(state.selectedFlag);
      break;
    case 'manageEnvs':
      content = renderManageEnvsModal();
      break;
    case 'manageGroups':
      content = renderManageGroupsModal();
      break;
    case 'targetingRollout':
      content = renderTargetingRolloutModal(state.selectedFlag);
      break;
  }

  backdrop.innerHTML = `<div class="modal-container">${content}</div>`;
  requestAnimationFrame(() => backdrop.classList.add('open'));
  attachModalListeners();
}

function renderLoginModal() {
  return `
    <div class="modal-header">
      <h3 class="modal-title" id="auth-modal-title">Sign In / Register</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <!-- Smooth Gliding Segmented Pill Control for Sign In / Register -->
      <div class="status-tabs auth-status-tabs" id="auth-status-tabs" style="width: 100%; margin-bottom: 1.35rem;">
        <span class="status-tab-indicator" id="auth-tab-indicator"></span>
        <button type="button" class="status-tab-btn active" id="tab-btn-signin" style="flex: 1; text-align: center;">Sign In</button>
        <button type="button" class="status-tab-btn" id="tab-btn-signup" style="flex: 1; text-align: center;">Register</button>
      </div>

      <!-- Sign In Form -->
      <form id="form-signin" class="auth-form-animated">
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="login-email">Email Address</label>
          <input type="email" id="login-email" class="form-input" placeholder="admin@example.com" required />
        </div>
        <div class="form-group" style="margin-bottom: 1.25rem;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.35rem;">
            <label class="form-label" for="login-password" style="margin-bottom: 0;">Password</label>
            <button type="button" id="btn-forgot-password-link" style="background: none; border: none; padding: 0; font-size: 0.78rem; color: var(--primary); cursor: pointer; text-decoration: underline; text-underline-offset: 3px; font-weight: 500;">Forgot Password?</button>
          </div>
          <input type="password" id="login-password" class="form-input" placeholder="••••••••" required />
        </div>
        <button type="submit" class="btn btn-primary" id="btn-signin-submit" style="width: 100%;">
          Sign In
        </button>
      </form>

      <!-- Register Form -->
      <form id="form-signup" class="auth-form-animated" style="display: none;">
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="reg-name">Full Name</label>
          <input type="text" id="reg-name" class="form-input" placeholder="Jane Doe" required />
        </div>
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="reg-email">Work Email</label>
          <input type="email" id="reg-email" class="form-input" placeholder="jane@company.com" required />
        </div>
        <div class="form-group" style="margin-bottom: 1.25rem;">
          <label class="form-label" for="reg-password">Password</label>
          <input type="password" id="reg-password" class="form-input" placeholder="Min 6 characters" minlength="6" required />
        </div>
        <button type="submit" class="btn btn-primary" id="btn-signup-submit" style="width: 100%;">
          Create Account
        </button>
      </form>

      <!-- Forgot Password / Reset Form -->
      <form id="form-forgot" class="auth-form-animated" style="display: none;">
        <p style="font-size: 0.82rem; color: var(--text-muted); margin-bottom: 1rem; line-height: 1.45;">
          Enter your registered email and a new password below to reset your access credentials.
        </p>
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="forgot-email">Registered Email Address</label>
          <input type="email" id="forgot-email" class="form-input" placeholder="admin@example.com" required />
        </div>
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="forgot-new-password">New Password</label>
          <input type="password" id="forgot-new-password" class="form-input" placeholder="Min 6 characters" minlength="6" required />
        </div>
        <div class="form-group" style="margin-bottom: 1.25rem;">
          <label class="form-label" for="forgot-confirm-password">Confirm New Password</label>
          <input type="password" id="forgot-confirm-password" class="form-input" placeholder="Repeat new password" minlength="6" required />
        </div>
        <button type="submit" class="btn btn-primary" id="btn-forgot-submit" style="width: 100%; margin-bottom: 0.85rem;">
          Reset Password
        </button>
        <div style="text-align: center;">
          <button type="button" id="btn-back-to-signin" style="background: none; border: none; color: var(--text-muted); font-size: 0.8rem; cursor: pointer; text-decoration: underline; text-underline-offset: 3px;">
            ← Back to Sign In
          </button>
        </div>
      </form>

      <!-- Inline Error & Success Message Boxes -->
      <div id="auth-error-msg" style="display: none; background: var(--danger-subtle); border: 1px solid var(--danger-border); color: var(--danger); padding: 0.55rem 0.85rem; border-radius: var(--radius-sm); font-size: 0.8rem; text-align: center; margin-top: 0.5rem;"></div>
      <div id="auth-success-msg" style="display: none; background: var(--success-subtle); border: 1px solid var(--success-border); color: var(--success); padding: 0.55rem 0.85rem; border-radius: var(--radius-sm); font-size: 0.8rem; text-align: center; margin-top: 0.5rem;"></div>

      <!-- Demo workspace shortcut -->
      <div id="auth-demo-section">
        <div style="display: flex; align-items: center; gap: 0.75rem; margin: 1rem 0 0.85rem;">
          <span style="flex: 1; height: 1px; background: var(--border);"></span>
          <span style="font-family: var(--font-mono); font-size: 0.68rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.08em;">or</span>
          <span style="flex: 1; height: 1px; background: var(--border);"></span>
        </div>
        <button type="button" class="btn btn-secondary" id="btn-demo-login" style="width: 100%;">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>
          Explore the Demo Workspace
        </button>
        <p style="font-size: 0.72rem; color: var(--text-muted); text-align: center; margin-top: 0.55rem;">Instant access with a shared admin account — no signup needed.</p>
      </div>
    </div>
  `;
}

function renderCreateFlagModal() {
  const envOptions = state.environments
    .map((e) => `<option value="${e.id}" ${e.id === state.currentEnvId ? 'selected' : ''}>${escapeHtml(e.name)}</option>`)
    .join('');

  return `
    <div class="modal-header">
      <h3 class="modal-title">Create Feature Flag</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <form id="create-flag-form">
      <div class="modal-body">
        <div class="form-group">
          <label class="form-label" for="create-flag-key">Flag Key</label>
          <input type="text" id="create-flag-key" class="form-input" placeholder="e.g. new_checkout_page" pattern="^[a-zA-Z0-9_\\-\\.]+$" required style="font-family: var(--font-mono);" />
          <span style="font-size: 0.72rem; color: var(--text-muted);">Lowercase letters, numbers, hyphens, and underscores only.</span>
        </div>

        <div class="form-group">
          <label class="form-label" for="create-flag-env">Target Environment</label>
          <select id="create-flag-env" class="form-select">
            ${envOptions}
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Data Type</label>
          <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.4rem;">
            <label class="status-tab-btn" style="display: flex; align-items: center; justify-content: center; gap: 0.35rem; cursor: pointer; border: 1px solid var(--border);">
              <input type="radio" name="flag-type" value="boolean" checked style="accent-color: var(--primary);" /> Bool
            </label>
            <label class="status-tab-btn" style="display: flex; align-items: center; justify-content: center; gap: 0.35rem; cursor: pointer; border: 1px solid var(--border);">
              <input type="radio" name="flag-type" value="string" style="accent-color: var(--primary);" /> String
            </label>
            <label class="status-tab-btn" style="display: flex; align-items: center; justify-content: center; gap: 0.35rem; cursor: pointer; border: 1px solid var(--border);">
              <input type="radio" name="flag-type" value="number" style="accent-color: var(--primary);" /> Num
            </label>
            <label class="status-tab-btn" style="display: flex; align-items: center; justify-content: center; gap: 0.35rem; cursor: pointer; border: 1px solid var(--border);">
              <input type="radio" name="flag-type" value="json" style="accent-color: var(--primary);" /> JSON
            </label>
          </div>
        </div>

        <div class="form-group" id="group-default-value">
          <label class="form-label">Default Value</label>
          <select id="create-flag-val-boolean" class="form-select">
            <option value="false">false (Inactive)</option>
            <option value="true">true (Active)</option>
          </select>
          <input type="text" id="create-flag-val-string" class="form-input" placeholder="e.g. dark_mode_v2" style="display: none;" />
          <input type="number" id="create-flag-val-number" class="form-input" placeholder="e.g. 100" step="any" style="display: none;" />
          <textarea id="create-flag-val-json" class="form-textarea" placeholder='{"theme": "dark"}' style="display: none; font-family: var(--font-mono);"></textarea>
        </div>

        <div class="form-group">
          <label class="form-label" for="create-flag-rollout">Initial Rollout (%)</label>
          <input type="number" id="create-flag-rollout" class="form-input" min="0" max="100" value="0" />
        </div>

        <div class="form-group">
          <label class="form-label" for="create-flag-desc">Description</label>
          <textarea id="create-flag-desc" class="form-textarea" placeholder="Explain what feature or logic this flag controls..."></textarea>
        </div>

        <div class="form-group">
          <label class="form-label" for="create-flag-team">Owner Team</label>
          <input type="text" id="create-flag-team" class="form-input" placeholder="e.g. Growth, Core Infra, Payments" />
        </div>

        <div style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.25rem;">
          <input type="checkbox" id="create-flag-enabled" style="accent-color: var(--primary); width: 16px; height: 16px;" />
          <label for="create-flag-enabled" style="font-size: 0.82rem; color: var(--text-primary); cursor: pointer;">
            Enable flag immediately upon creation
          </label>
        </div>
      </div>

      <div class="modal-footer">
        <button type="button" class="btn btn-secondary" id="btn-cancel-create">Cancel</button>
        <button type="submit" class="btn btn-primary">Create Feature Flag</button>
      </div>
    </form>
  `;
}

function renderEditFlagModal(flag) {
  if (!flag) return '';
  const valueDisplay = typeof flag.default_value === 'object' ? JSON.stringify(flag.default_value) : String(flag.default_value);

  return `
    <div class="modal-header">
      <h3 class="modal-title">Edit Flag — ${escapeHtml(flag.key)}</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <form id="edit-flag-form" data-flag-id="${flag.id}" data-flag-type="${flag.type}">
      <div class="modal-body">
        <div class="form-group">
          <label class="form-label">Flag Key (Fixed Identifier)</label>
          <input type="text" class="form-input" value="${escapeHtml(flag.key)}" disabled style="font-family: var(--font-mono); opacity: 0.6;" />
        </div>

        <div class="form-group">
          <label class="form-label" for="edit-flag-value">Default Value (${flag.type})</label>
          ${flag.type === 'boolean'
      ? `
                <select id="edit-flag-value" class="form-select">
                  <option value="true" ${flag.default_value === true ? 'selected' : ''}>true</option>
                  <option value="false" ${flag.default_value === false ? 'selected' : ''}>false</option>
                </select>
              `
      : flag.type === 'json'
        ? `<textarea id="edit-flag-value" class="form-textarea" style="font-family: var(--font-mono);">${escapeHtml(valueDisplay)}</textarea>`
        : `<input type="${flag.type === 'number' ? 'number' : 'text'}" id="edit-flag-value" class="form-input" value="${escapeHtml(valueDisplay)}" />`
    }
        </div>

        <div class="form-group">
          <label class="form-label" for="edit-flag-desc">Description</label>
          <textarea id="edit-flag-desc" class="form-textarea">${escapeHtml(flag.description || '')}</textarea>
        </div>

        <div class="form-group">
          <label class="form-label" for="edit-flag-team">Owner Team</label>
          <input type="text" id="edit-flag-team" class="form-input" value="${escapeHtml(flag.owner_team || '')}" />
        </div>

        <div style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.25rem;">
          <input type="checkbox" id="edit-flag-enabled" ${flag.enabled ? 'checked' : ''} style="accent-color: var(--primary); width: 16px; height: 16px;" />
          <label for="edit-flag-enabled" style="font-size: 0.82rem; color: var(--text-primary); cursor: pointer;">
            Flag status is active (enabled)
          </label>
        </div>
      </div>

      <div class="modal-footer">
        <button type="button" class="btn btn-secondary" id="btn-cancel-edit">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Changes</button>
      </div>
    </form>
  `;
}

function renderDeleteFlagModal(flag) {
  if (!flag) return '';
  return `
    <div class="modal-header">
      <h3 class="modal-title">Delete Feature Flag</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <p style="font-size: 0.88rem; color: var(--text-secondary); line-height: 1.6;">
        Are you sure you want to delete <strong style="color: var(--text-primary); font-family: var(--font-mono);">${escapeHtml(flag.key)}</strong>?
        This action cannot be undone and will delete all associated targeting rules.
      </p>
    </div>

    <div class="modal-footer">
      <button type="button" class="btn btn-secondary" id="btn-cancel-delete">Cancel</button>
      <button type="button" class="btn btn-danger" id="btn-confirm-delete" data-flag-id="${flag.id}" data-flag-key="${escapeHtml(flag.key)}">
        Permanently Delete Flag
      </button>
    </div>
  `;
}

function renderSnippetModal(flag) {
  if (!flag) return '';
  const snippetBaseUrl = API_BASE_URL || (typeof window !== 'undefined' ? window.location.origin : 'http://127.0.0.1:8000');
  const pythonSnippet = `import requests

res = requests.post(
    "${snippetBaseUrl}/api/v1/flags/${flag.id}/evaluate",
    json={"user_id": "cust_123"}
)
decision = res.json()
if decision["value"]:
    # Run new release logic
    pass
else:
    # Run fallback default
    pass`;

  const curlSnippet = `curl -X POST "${snippetBaseUrl}/api/v1/flags/${flag.id}/evaluate" \\
  -H "Content-Type: application/json" \\
  -d '{"user_id": "user_456"}'`;

  return `
    <div class="modal-header">
      <h3 class="modal-title">SDK Integration — ${escapeHtml(flag.key)}</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <p style="font-size: 0.82rem; color: var(--text-muted);">
        Evaluate this flag at runtime from your application backend or microservices:
      </p>

      <div class="form-group">
        <label class="form-label">cURL</label>
        <pre class="flag-val-preview" style="max-width: 100%; white-space: pre-wrap; padding: 0.75rem; color: var(--primary);">${escapeHtml(curlSnippet)}</pre>
      </div>

      <div class="form-group">
        <label class="form-label">Python</label>
        <pre class="flag-val-preview" style="max-width: 100%; white-space: pre-wrap; padding: 0.75rem; color: var(--text-primary);">${escapeHtml(pythonSnippet)}</pre>
      </div>
    </div>

    <div class="modal-footer">
      <button class="btn btn-secondary" id="modal-close-btn-footer">Close</button>
    </div>
  `;
}

function renderManageEnvsModal() {
  const envList = state.environments
    .map((e) => {
      const isCurrent = e.id === state.currentEnvId;
      const flagsCount = typeof e.flags_count === 'number'
        ? (isCurrent && state.allFlags && state.allFlags.length > 0 ? state.allFlags.length : e.flags_count)
        : (isCurrent && state.allFlags ? state.allFlags.length : 0);
      return `
        <div style="display: flex; align-items: center; justify-content: space-between; padding: 0.75rem 1rem; border-radius: var(--radius-sm); border: 1px solid var(--border); background: var(--bg-app); margin-bottom: 0.5rem;">
          <div>
            <div style="display: flex; align-items: center; gap: 0.45rem;">
              <strong style="color: var(--text-primary); font-size: 0.88rem;">${escapeHtml(e.name)}</strong>
              ${isCurrent ? `<span class="badge badge-active">Active</span>` : ''}
              <span class="badge" style="background: rgba(255,255,255,0.06); color: var(--text-muted);">${flagsCount} flags</span>
            </div>
            <p style="font-size: 0.75rem; color: var(--text-muted); margin: 0.15rem 0 0 0;">${escapeHtml(e.description || 'No description.')}</p>
          </div>
          <div style="display: flex; align-items: center; gap: 0.35rem;">
            ${!isCurrent ? `<button class="btn btn-secondary btn-sm btn-switch-env-btn" data-env-id="${e.id}">Switch</button>` : ''}
            <button class="btn btn-danger btn-sm btn-delete-env-btn" data-env-id="${e.id}" data-env-name="${escapeHtml(e.name)}" title="Delete environment">✕</button>
          </div>
        </div>
      `;
    })
    .join('');

  return `
    <div class="modal-header">
      <h3 class="modal-title">Environment Management</h3>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <div class="form-group">
        <label class="form-label">Configured Environments</label>
        <div>${envList}</div>
      </div>

      <hr style="border: 0; border-top: 1px solid var(--border); margin: 0.5rem 0;" />

      <form id="create-env-form">
        <strong style="font-size: 0.85rem; color: var(--text-primary); display: block; margin-bottom: 0.65rem;">+ Create New Environment</strong>
        <div class="form-group" style="margin-bottom: 0.65rem;">
          <label class="form-label" for="new-env-name">Environment Name</label>
          <input type="text" id="new-env-name" class="form-input" placeholder="e.g. Staging, QA-Testing, Production" required />
        </div>
        <div class="form-group" style="margin-bottom: 0.85rem;">
          <label class="form-label" for="new-env-desc">Description</label>
          <input type="text" id="new-env-desc" class="form-input" placeholder="e.g. Pre-production testing environment" />
        </div>
        <button type="submit" class="btn btn-primary btn-sm">Create Environment</button>
      </form>
    </div>

    <div class="modal-footer">
      <button class="btn btn-secondary" id="modal-close-btn-footer">Done</button>
    </div>
  `;
}

function renderManageGroupsModal() {
  const groupCards =
    state.groups.length === 0
      ? `<div style="text-align: center; padding: 1.75rem 1rem; color: var(--text-muted); font-size: 0.85rem; border: 1px dashed var(--border); border-radius: var(--radius-sm);">No user groups created yet. Create a group below to start targeting user cohorts.</div>`
      : state.groups
        .map(
          (g) => `
        <div style="background: var(--bg-app); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 0.85rem 1rem; margin-bottom: 0.75rem;">
          <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.4rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <strong style="color: var(--text-primary); font-size: 0.9rem; font-family: var(--font-mono);">${escapeHtml(g.name)}</strong>
              <span class="badge" style="background: var(--primary-subtle); color: var(--primary); font-size: 0.7rem;">${g.member_count} ${g.member_count === 1 ? 'member' : 'members'}</span>
            </div>
            <button class="btn btn-danger btn-sm btn-del-group" data-group-id="${g.id}" data-group-name="${escapeHtml(g.name)}" title="Delete Group" style="padding: 0.2rem 0.5rem;">✕</button>
          </div>
          ${g.description ? `<p style="font-size: 0.78rem; color: var(--text-muted); margin-bottom: 0.6rem;">${escapeHtml(g.description)}</p>` : ''}
          <form class="form-add-group-member" data-group-id="${g.id}" style="display: flex; gap: 0.45rem; margin-top: 0.45rem;">
            <input type="text" class="form-input form-input-sm group-member-input" placeholder="Enter User ID (e.g. user_42, beta_tester)" style="flex: 1; font-family: var(--font-mono); font-size: 0.78rem;" required />
            <button type="submit" class="btn btn-secondary btn-sm" style="white-space: nowrap;">+ Add Member</button>
          </form>
        </div>
      `
        )
        .join('');

  return `
    <div class="modal-header">
      <div>
        <h3 class="modal-title">User Groups & Cohorts</h3>
        <span style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--font-mono);">Milestone 3 Audience Targeting</span>
      </div>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <!-- Create New Group -->
      <form id="form-create-group" style="background: var(--bg-surface); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 1rem;">
        <strong style="font-size: 0.85rem; color: var(--text-primary); display: block; margin-bottom: 0.65rem;">+ Create New User Group</strong>
        <div class="form-group" style="margin-bottom: 0.6rem;">
          <label class="form-label" for="new-group-name">Group Name *</label>
          <input type="text" id="new-group-name" class="form-input" placeholder="e.g. beta_testers, anz_vip, enterprise_tier" style="font-family: var(--font-mono);" required />
        </div>
        <div class="form-group" style="margin-bottom: 0.75rem;">
          <label class="form-label" for="new-group-desc">Description (Optional)</label>
          <input type="text" id="new-group-desc" class="form-input" placeholder="e.g. Internal cohort enrolled in preview releases" />
        </div>
        <button type="submit" class="btn btn-primary btn-sm" style="width: 100%;">Create Group</button>
      </form>

      <!-- Existing Groups List -->
      <div>
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
          <strong style="font-size: 0.85rem; color: var(--text-primary);">Configured Groups</strong>
          <span style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--font-mono);">${state.groups.length} active</span>
        </div>
        <div>${groupCards}</div>
      </div>
    </div>

    <div class="modal-footer">
      <button class="btn btn-secondary" id="modal-close-btn-footer">Done</button>
    </div>
  `;
}

// ============================================================================
// Milestone 3: Targeting Rules & Rollout Studio Modal
// ============================================================================

function renderTargetingRolloutModal(flag) {
  if (!flag) return '';
  const rolloutPct = flag.rollout_percentage || 0;
  const rules = state.selectedFlagRules || [];

  const rulesTable =
    rules.length === 0
      ? `<p style="font-size: 0.78rem; color: var(--text-muted); padding: 0.5rem 0;">No targeting rules configured yet.</p>`
      : rules
        .map(
          (r) => `
        <div style="display: flex; align-items: center; justify-content: space-between; padding: 0.6rem 0.85rem; background: var(--bg-app); border: 1px solid var(--border); border-radius: var(--radius-sm); margin-bottom: 0.45rem; font-size: 0.78rem;">
          <div style="display: flex; align-items: center; gap: 0.5rem;">
            <span class="badge" style="background: var(--bg-subtle); color: var(--text-primary); font-family: var(--font-mono);">#${r.priority}</span>
            <span class="badge badge-boolean">${escapeHtml(r.rule_type)}</span>
            <span style="font-family: var(--font-mono); color: var(--text-secondary);">${escapeHtml(r.attribute)} ${escapeHtml(r.operator)} ${escapeHtml(JSON.stringify(r.value))}</span>
            <span style="color: ${r.result ? 'var(--primary)' : 'var(--text-muted)'}; font-weight: 600;">➔ ${r.result ? 'ON' : 'OFF'}</span>
          </div>
          <button class="btn btn-danger btn-sm btn-del-rule" data-rule-id="${r.id}" style="padding: 0.15rem 0.45rem;">✕</button>
        </div>
      `
        )
        .join('');

  return `
    <div class="modal-header">
      <div>
        <h3 class="modal-title">Targeting & Rollout — ${escapeHtml(flag.key)}</h3>
        <span style="font-size: 0.75rem; color: var(--text-muted); font-family: var(--font-mono);">Milestone 3 Release Controls</span>
      </div>
      <button class="modal-close" id="modal-close-btn">✕</button>
    </div>

    <div class="modal-body">
      <!-- 1. Percentage Rollout Slider -->
      <div style="background: var(--bg-app); border: 1px solid var(--border); padding: 1rem; border-radius: var(--radius-md);">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
          <strong style="font-size: 0.85rem; color: var(--text-primary);">Percentage Rollout (Stable Hashing)</strong>
          <span id="slider-val-readout" style="font-family: var(--font-mono); font-size: 0.95rem; font-weight: 700; color: var(--primary);">${rolloutPct}%</span>
        </div>
        <input
          type="range"
          id="rollout-slider"
          min="0"
          max="100"
          value="${rolloutPct}"
          style="width: 100%; accent-color: var(--primary); cursor: pointer; margin-bottom: 0.5rem;"
        />
        <div style="display: flex; justify-content: flex-end;">
          <button class="btn btn-primary btn-sm" id="btn-save-rollout" data-flag-id="${flag.id}">Save Rollout</button>
        </div>
      </div>

      <!-- 2. Kill Switch -->
      <div style="display: flex; align-items: center; justify-content: space-between; background: var(--bg-app); border: 1px solid var(--border); padding: 0.85rem 1rem; border-radius: var(--radius-md);">
        <div>
          <strong style="font-size: 0.85rem; color: var(--text-primary); display: block;">Global Kill Switch</strong>
          <span style="font-size: 0.75rem; color: var(--text-muted);">Instantly cuts off feature access for all users</span>
        </div>
        <button class="btn ${flag.enabled ? 'btn-danger' : 'btn-primary'} btn-sm" id="btn-toggle-killswitch" data-flag-id="${flag.id}" data-enabled="${flag.enabled}">
          ${flag.enabled ? 'Kill Switch (Disable)' : 'Enable Flag'}
        </button>
      </div>

      <!-- 3. Targeting Rules -->
      <div style="background: var(--bg-surface); border: 1px solid var(--border); padding: 1rem; border-radius: var(--radius-md);">
        <strong style="font-size: 0.85rem; color: var(--text-primary); display: block; margin-bottom: 0.65rem;">Active Targeting Rules</strong>
        <div id="rules-container">${rulesTable}</div>

        <form id="form-add-rule" style="margin-top: 0.85rem; padding-top: 0.85rem; border-top: 1px dashed var(--border);">
          <strong style="font-size: 0.78rem; color: var(--text-secondary); display: block; margin-bottom: 0.45rem;">+ Add Targeting Rule</strong>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.45rem; margin-bottom: 0.45rem;">
            <select id="rule-type-select" class="form-select">
              <option value="user">User Targeting</option>
              <option value="group">Group Targeting</option>
              <option value="attribute">Attribute Rule</option>
            </select>
            <select id="rule-op-select" class="form-select">
              <option value="EQUALS">EQUALS</option>
              <option value="IN">IN</option>
              <option value="NOT_IN">NOT_IN</option>
              <option value="CONTAINS">CONTAINS</option>
            </select>
          </div>
          <div id="rule-attr-row" style="display: none; margin-bottom: 0.45rem;">
            <input type="text" id="rule-attr-name" class="form-input" placeholder="Custom attribute key (e.g. country, plan, tier)" style="font-family: var(--font-mono); font-size: 0.8rem;" />
          </div>
          <div style="display: grid; grid-template-columns: 2fr 1fr; gap: 0.45rem; margin-bottom: 0.45rem;">
            <div id="rule-val-wrap">
              <input type="text" id="rule-val-input" class="form-input" placeholder="User ID (e.g. vip_user, usr_101)" required />
            </div>
            <select id="rule-result-select" class="form-select">
              <option value="true">Result: ON</option>
              <option value="false">Result: OFF</option>
            </select>
          </div>
          <button type="submit" class="btn btn-secondary btn-sm" style="width: 100%;">Add Rule</button>
        </form>
      </div>

      <!-- 4. Live Evaluation Simulator Console -->
      <div style="background: var(--bg-app); border: 1px solid var(--border); padding: 1rem; border-radius: var(--radius-md);">
        <strong style="font-size: 0.85rem; color: var(--text-primary); display: block; margin-bottom: 0.35rem;">Live User Evaluation Simulator</strong>
        <p style="font-size: 0.75rem; color: var(--text-muted); margin-bottom: 0.65rem;">Simulate flag evaluation for any end-user ID & custom attributes to verify rule precedence and stable hashing.</p>

        <div style="display: flex; flex-direction: column; gap: 0.45rem; margin-bottom: 0.65rem;">
          <input type="text" id="sim-user-id" class="form-input" placeholder="User ID (e.g. cust_123, vip_user)" style="font-family: var(--font-mono);" />
          <input type="text" id="sim-custom-attrs" class="form-input" placeholder='Custom attributes JSON (e.g. {"country": "NZ", "tier": "gold"})' style="font-family: var(--font-mono); font-size: 0.78rem;" />
          <button type="button" class="btn btn-primary btn-sm" id="btn-run-sim" data-flag-id="${flag.id}">Evaluate Flag</button>
        </div>

        ${state.evalResult
      ? `
          <div style="background: var(--bg-subtle); border: 1px solid var(--border); padding: 0.75rem; border-radius: var(--radius-sm); font-family: var(--font-mono); font-size: 0.78rem;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.35rem;">
              <span style="color: var(--text-muted);">Evaluated Status:</span>
              <strong style="color: ${state.evalResult.enabled ? 'var(--primary)' : 'var(--text-muted)'};">${state.evalResult.enabled ? 'ON (Active)' : 'OFF (Disabled)'}</strong>
            </div>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.35rem;">
              <span style="color: var(--text-muted);">Served Value:</span>
              <span style="color: var(--text-primary); font-weight: 600;">${escapeHtml(JSON.stringify(state.evalResult.value))}</span>
            </div>
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.35rem;">
              <span style="color: var(--text-muted);">Reason Code:</span>
              <span class="badge" style="background: var(--primary-subtle); color: var(--primary); border: 1px solid var(--primary-border);">${escapeHtml(state.evalResult.reason)}</span>
            </div>
            <div style="display: flex; justify-content: space-between;">
              <span style="color: var(--text-muted);">Stable Hash Bucket:</span>
              <span style="color: var(--text-primary); font-weight: 600;">${state.evalResult.rollout_bucket ?? 'N/A'} / 100</span>
            </div>
          </div>
        `
      : ''
    }
      </div>
    </div>

    <div class="modal-footer">
      <button class="btn btn-secondary" id="modal-close-btn-footer">Done</button>
    </div>
  `;
}

// ============================================================================
// Event Listeners & Binding
// ============================================================================

function attachCardListeners() {
  document.querySelectorAll('.flag-status-toggle').forEach((toggle) => {
    toggle.addEventListener('change', (e) => {
      const flagId = parseInt(e.target.dataset.flagId, 10);
      const currentStatus = e.target.dataset.currentStatus === 'true';
      toggleFlagStatus(flagId, currentStatus);
    });
  });

  document.querySelectorAll('.btn-copy-key').forEach((btn) => {
    btn.addEventListener('click', () => {
      copyToClipboard(btn.dataset.copyKey, btn.id);
    });
  });

  document.querySelectorAll('.btn-edit-flag').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.allFlags.find((f) => f.id === flagId) || state.flags.find((f) => f.id === flagId);
      if (flag) openModal('editFlag', flag);
    });
  });

  document.querySelectorAll('.btn-delete-flag').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.allFlags.find((f) => f.id === flagId) || state.flags.find((f) => f.id === flagId);
      if (flag) openModal('deleteFlag', flag);
    });
  });

  document.querySelectorAll('.btn-view-snippet').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.allFlags.find((f) => f.id === flagId) || state.flags.find((f) => f.id === flagId);
      if (flag) openModal('snippet', flag);
    });
  });

  document.querySelectorAll('.btn-targeting-rollout').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.allFlags.find((f) => f.id === flagId) || state.flags.find((f) => f.id === flagId);
      if (flag) openModal('targetingRollout', flag);
    });
  });
}

function attachForgotPasswordHandlers() {
  const forgotLink = document.getElementById('btn-forgot-password-link');
  const backToSigninBtn = document.getElementById('btn-back-to-signin');
  const forgotSection = document.getElementById('form-forgot');
  const authModalTitle = document.getElementById('auth-modal-title');
  const authSuccessMsg = document.getElementById('auth-success-msg');
  const authTabs = document.getElementById('auth-status-tabs');
  const signinSection = document.getElementById('form-signin');
  const signupSection = document.getElementById('form-signup');
  const signinTab = document.getElementById('tab-btn-signin');
  const signupTab = document.getElementById('tab-btn-signup');
  const authDemoSection = document.getElementById('auth-demo-section');

  if (forgotLink && forgotSection) {
    forgotLink.addEventListener('click', () => {
      if (authTabs) authTabs.style.display = 'none';
      if (signinSection) signinSection.style.display = 'none';
      if (signupSection) signupSection.style.display = 'none';
      if (authDemoSection) authDemoSection.style.display = 'none';
      if (authModalTitle) authModalTitle.textContent = 'Reset Password';

      const errEl = document.getElementById('auth-error-msg');
      if (errEl) errEl.style.display = 'none';
      if (authSuccessMsg) authSuccessMsg.style.display = 'none';

      const loginEmailVal = document.getElementById('login-email')?.value?.trim();
      const forgotEmailInput = document.getElementById('forgot-email');
      if (forgotEmailInput && loginEmailVal) {
        forgotEmailInput.value = loginEmailVal;
      }

      forgotSection.style.display = 'block';
      forgotSection.style.opacity = '0';
      forgotSection.style.transform = 'translateY(4px)';
      requestAnimationFrame(() => {
        forgotSection.style.opacity = '1';
        forgotSection.style.transform = 'translateY(0)';
      });
    });
  }

  if (backToSigninBtn) {
    backToSigninBtn.addEventListener('click', () => {
      if (forgotSection) forgotSection.style.display = 'none';
      if (authTabs) authTabs.style.display = 'flex';
      if (authDemoSection) authDemoSection.style.display = 'block';
      if (authModalTitle) authModalTitle.textContent = 'Sign In / Register';

      const errEl = document.getElementById('auth-error-msg');
      if (errEl) errEl.style.display = 'none';
      if (authSuccessMsg) authSuccessMsg.style.display = 'none';

      if (signinTab) signinTab.classList.add('active');
      if (signupTab) signupTab.classList.remove('active');
      if (authTabs) updateTabIndicator(authTabs);

      if (signinSection) {
        signinSection.style.display = 'block';
        signinSection.style.opacity = '0';
        signinSection.style.transform = 'translateY(4px)';
        requestAnimationFrame(() => {
          signinSection.style.opacity = '1';
          signinSection.style.transform = 'translateY(0)';
        });
      }
    });
  }

  if (forgotSection) {
    forgotSection.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('forgot-email').value.trim();
      const newPass = document.getElementById('forgot-new-password').value;
      const confirmPass = document.getElementById('forgot-confirm-password').value;
      const submitBtn = document.getElementById('btn-forgot-submit');
      const errEl = document.getElementById('auth-error-msg');

      if (errEl) errEl.style.display = 'none';
      if (authSuccessMsg) authSuccessMsg.style.display = 'none';

      if (newPass !== confirmPass) {
        if (errEl) {
          errEl.textContent = 'Passwords do not match.';
          errEl.style.display = 'block';
        }
        return;
      }

      if (newPass.length < 6) {
        if (errEl) {
          errEl.textContent = 'Password must be at least 6 characters.';
          errEl.style.display = 'block';
        }
        return;
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = 'Resetting Password...';
      }

      try {
        const res = await resetPasswordUser(email, newPass);
        showToast(res.message || 'Password reset successfully! Please sign in.', 'success');

        const loginEmailInput = document.getElementById('login-email');
        if (loginEmailInput) loginEmailInput.value = email;
        const loginPassInput = document.getElementById('login-password');
        if (loginPassInput) loginPassInput.value = '';

        if (forgotSection) forgotSection.style.display = 'none';
        if (authTabs) authTabs.style.display = 'flex';
        if (authModalTitle) authModalTitle.textContent = 'Sign In / Register';
        if (signinTab) signinTab.classList.add('active');
        if (signupTab) signupTab.classList.remove('active');
        if (authTabs) updateTabIndicator(authTabs);

        if (signinSection) {
          signinSection.style.display = 'block';
        }
        if (authDemoSection) authDemoSection.style.display = 'block';
        if (authSuccessMsg) {
          authSuccessMsg.textContent = 'Password updated successfully! Please sign in with your new password.';
          authSuccessMsg.style.display = 'block';
        }
      } catch (err) {
        if (errEl) {
          errEl.textContent = err.message || 'Failed to reset password.';
          errEl.style.display = 'block';
        }
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = 'Reset Password';
        }
      }
    });
  }
}

function attachMainEventListeners() {
  // Smooth Custom Animated Environment Dropdown
  const envDropdown = document.getElementById('env-dropdown');
  const envTrigger = document.getElementById('env-dropdown-trigger');
  const envLabel = document.getElementById('env-dropdown-label');
  if (envDropdown && envTrigger) {
    envTrigger.addEventListener('click', (e) => {
      e.stopPropagation();
      const typeDrop = document.getElementById('type-dropdown');
      if (typeDrop) typeDrop.classList.remove('open');
      envDropdown.classList.toggle('open');
    });

    envDropdown.querySelectorAll('.custom-dropdown-item').forEach((item) => {
      item.addEventListener('click', async (e) => {
        e.stopPropagation();
        envDropdown.querySelectorAll('.custom-dropdown-item').forEach((i) => i.classList.remove('active'));
        item.classList.add('active');
        if (envLabel) envLabel.textContent = item.textContent.trim();
        envDropdown.classList.remove('open');
        const envId = parseInt(item.dataset.envId, 10);
        if (state.currentEnvId !== envId) {
          state.currentEnvId = envId;
          await loadFlags();
          renderApp();
        }
      });
    });

    document.addEventListener('click', () => {
      envDropdown.classList.remove('open');
    });
  }

  const manageEnvsBtn = document.getElementById('btn-open-manage-envs');
  if (manageEnvsBtn) {
    manageEnvsBtn.addEventListener('click', async () => {
      if (!state.token) {
        openModal('login');
      } else {
        await loadEnvironments();
        openModal('manageEnvs');
      }
    });
  }

  // Forgot Password / Reset Password Handlers
  attachForgotPasswordHandlers();

  const manageGroupsBtn = document.getElementById('btn-open-manage-groups');
  if (manageGroupsBtn) {
    manageGroupsBtn.addEventListener('click', () => {
      if (!state.token) openModal('login');
      else openModal('manageGroups');
    });
  }

  const toggleThemeBtn = document.getElementById('btn-toggle-theme');
  if (toggleThemeBtn) {
    toggleThemeBtn.addEventListener('click', toggleTheme);
  }

  const logoutBtn = document.getElementById('btn-logout');
  if (logoutBtn) logoutBtn.addEventListener('click', logout);

  const openLoginBtn = document.getElementById('btn-open-login');
  if (openLoginBtn) openLoginBtn.addEventListener('click', () => openModal('login'));

  const ctaLoginBtn = document.getElementById('btn-cta-login');
  if (ctaLoginBtn) ctaLoginBtn.addEventListener('click', () => openModal('login'));

  const searchInput = document.getElementById('search-flags-input');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value;
      applyFilters();
      updateFilteredCards();
    });
  }

  // Smooth Segmented Tab Movement
  const statusTabs = document.getElementById('status-tabs-group');
  if (statusTabs) {
    statusTabs.querySelectorAll('.status-tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        statusTabs.querySelectorAll('.status-tab-btn').forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        updateTabIndicator(statusTabs);
        state.statusFilter = btn.dataset.filter;
        applyFilters();
        updateFilteredCards();
      });
    });
  }

  // Smooth Custom Animated Type Dropdown
  const typeDropdown = document.getElementById('type-dropdown');
  const typeTrigger = document.getElementById('type-dropdown-trigger');
  const typeLabel = document.getElementById('type-dropdown-label');
  if (typeDropdown && typeTrigger) {
    typeTrigger.addEventListener('click', (e) => {
      e.stopPropagation();
      const envDrop = document.getElementById('env-dropdown');
      if (envDrop) envDrop.classList.remove('open');
      typeDropdown.classList.toggle('open');
    });

    typeDropdown.querySelectorAll('.custom-dropdown-item').forEach((item) => {
      item.addEventListener('click', (e) => {
        e.stopPropagation();
        typeDropdown.querySelectorAll('.custom-dropdown-item').forEach((i) => i.classList.remove('active'));
        item.classList.add('active');
        if (typeLabel) typeLabel.textContent = item.textContent;
        state.typeFilter = item.dataset.val;
        typeDropdown.classList.remove('open');
        applyFilters();
        updateFilteredCards();
      });
    });

    document.addEventListener('click', () => {
      typeDropdown.classList.remove('open');
    });
  }

  const refreshBtn = document.getElementById('btn-refresh-flags');
  if (refreshBtn) {
    refreshBtn.addEventListener('click', async () => {
      refreshBtn.style.transform = 'rotate(180deg)';
      await loadFlags();
      setTimeout(() => (refreshBtn.style.transform = 'none'), 300);
      renderApp();
      showToast('Flags refreshed from database.', 'info');
    });
  }

  const createTrigger = document.getElementById('btn-create-flag-trigger');
  if (createTrigger) {
    createTrigger.addEventListener('click', () => {
      if (!state.token) openModal('login');
      else openModal('createFlag');
    });
  }

  const emptyCreateTrigger = document.getElementById('btn-empty-create-flag');
  if (emptyCreateTrigger) {
    emptyCreateTrigger.addEventListener('click', () => openModal('createFlag'));
  }

  attachCardListeners();
}

function attachModalListeners() {
  const closeBtns = document.querySelectorAll('#modal-close-btn, #modal-close-btn-footer, #btn-cancel-create, #btn-cancel-edit, #btn-cancel-delete');
  closeBtns.forEach((btn) => btn.addEventListener('click', closeModal));

  // One-click demo access
  const demoBtn = document.getElementById('btn-demo-login');
  if (demoBtn) {
    demoBtn.addEventListener('click', async () => {
      const original = demoBtn.innerHTML;
      demoBtn.disabled = true;
      demoBtn.textContent = 'Opening demo workspace…';
      const errEl = document.getElementById('auth-error-msg');
      if (errEl) errEl.style.display = 'none';
      try {
        await demoLogin();
      } catch (err) {
        demoBtn.disabled = false;
        demoBtn.innerHTML = original;
        if (errEl) {
          errEl.textContent = err.message || 'Could not open the demo workspace.';
          errEl.style.display = 'block';
        }
      }
    });
  }

  const authTabs = document.getElementById('auth-status-tabs');
  const signinTab = document.getElementById('tab-btn-signin');
  const signupTab = document.getElementById('tab-btn-signup');
  const signinSection = document.getElementById('form-signin');
  const signupSection = document.getElementById('form-signup');

  if (signinTab && signupTab && authTabs) {
    requestAnimationFrame(() => updateTabIndicator(authTabs));

    signinTab.addEventListener('click', () => {
      signinTab.classList.add('active');
      signupTab.classList.remove('active');
      updateTabIndicator(authTabs);
      if (signupSection) signupSection.style.display = 'none';
      if (signinSection) {
        signinSection.style.display = 'block';
        signinSection.style.opacity = '0';
        signinSection.style.transform = 'translateY(4px)';
        requestAnimationFrame(() => {
          signinSection.style.opacity = '1';
          signinSection.style.transform = 'translateY(0)';
        });
      }
      const errEl = document.getElementById('auth-error-msg');
      if (errEl) errEl.style.display = 'none';
      const successEl = document.getElementById('auth-success-msg');
      if (successEl) successEl.style.display = 'none';
    });

    signupTab.addEventListener('click', () => {
      signupTab.classList.add('active');
      signinTab.classList.remove('active');
      updateTabIndicator(authTabs);
      if (signinSection) signinSection.style.display = 'none';
      if (signupSection) {
        signupSection.style.display = 'block';
        signupSection.style.opacity = '0';
        signupSection.style.transform = 'translateY(4px)';
        requestAnimationFrame(() => {
          signupSection.style.opacity = '1';
          signupSection.style.transform = 'translateY(0)';
        });
      }
      const errEl = document.getElementById('auth-error-msg');
      if (errEl) errEl.style.display = 'none';
      const successEl = document.getElementById('auth-success-msg');
      if (successEl) successEl.style.display = 'none';
    });
  }

  if (signinSection) {
    signinSection.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('login-email').value;
      const pass = document.getElementById('login-password').value;
      const submitBtn = document.getElementById('btn-signin-submit');
      const errEl = document.getElementById('auth-error-msg');
      const successEl = document.getElementById('auth-success-msg');
      if (errEl) errEl.style.display = 'none';
      if (successEl) successEl.style.display = 'none';
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = 'Authenticating...';
      }
      try {
        await loginUser(email, pass);
      } catch (err) {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = 'Sign In';
        }
        if (errEl) {
          errEl.textContent = err.message;
          errEl.style.display = 'block';
        }
      }
    });
  }

  if (signupSection) {
    signupSection.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('reg-name').value.trim();
      const email = document.getElementById('reg-email').value.trim();
      const pass = document.getElementById('reg-password').value;
      const submitBtn = document.getElementById('btn-signup-submit');
      const errEl = document.getElementById('auth-error-msg');
      const successEl = document.getElementById('auth-success-msg');
      if (errEl) errEl.style.display = 'none';
      if (successEl) successEl.style.display = 'none';
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = 'Creating Account...';
      }
      try {
        await registerUser(name, email, pass);
      } catch (err) {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = 'Create Account';
        }
        if (errEl) {
          errEl.textContent = err.message;
          errEl.style.display = 'block';
        }
      }
    });
  }

  const createForm = document.getElementById('create-flag-form');
  if (createForm) {
    const radios = createForm.querySelectorAll('input[name="flag-type"]');
    const valBool = document.getElementById('create-flag-val-boolean');
    const valStr = document.getElementById('create-flag-val-string');
    const valNum = document.getElementById('create-flag-val-number');
    const valJson = document.getElementById('create-flag-val-json');

    radios.forEach((r) => {
      r.addEventListener('change', (e) => {
        valBool.style.display = 'none';
        valStr.style.display = 'none';
        valNum.style.display = 'none';
        valJson.style.display = 'none';

        if (e.target.value === 'boolean') valBool.style.display = 'block';
        if (e.target.value === 'string') valStr.style.display = 'block';
        if (e.target.value === 'number') valNum.style.display = 'block';
        if (e.target.value === 'json') valJson.style.display = 'block';
      });
    });

    createForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const key = document.getElementById('create-flag-key').value.trim();
      const envId = parseInt(document.getElementById('create-flag-env').value, 10);
      const type = createForm.querySelector('input[name="flag-type"]:checked').value;
      const enabled = document.getElementById('create-flag-enabled').checked;
      const rollout = parseInt(document.getElementById('create-flag-rollout').value || '0', 10);
      const desc = document.getElementById('create-flag-desc').value.trim();
      const team = document.getElementById('create-flag-team').value.trim();

      let defaultValue;
      if (type === 'boolean') defaultValue = valBool.value === 'true';
      else if (type === 'string') defaultValue = valStr.value;
      else if (type === 'number') defaultValue = Number(valNum.value);
      else if (type === 'json') {
        try {
          defaultValue = JSON.parse(valJson.value);
        } catch {
          showToast('Invalid JSON syntax in default value.', 'error');
          return;
        }
      }

      await createFlagSubmit({
        key,
        environment_id: envId,
        type,
        default_value: defaultValue,
        enabled,
        rollout_percentage: rollout,
        description: desc || null,
        owner_team: team || null,
      });
    });
  }

  const editForm = document.getElementById('edit-flag-form');
  if (editForm) {
    editForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const flagId = parseInt(editForm.dataset.flagId, 10);
      const flagType = editForm.dataset.flagType;
      const enabled = document.getElementById('edit-flag-enabled').checked;
      const desc = document.getElementById('edit-flag-desc').value.trim();
      const team = document.getElementById('edit-flag-team').value.trim();
      const valInput = document.getElementById('edit-flag-value');

      let defaultValue;
      if (flagType === 'boolean') defaultValue = valInput.value === 'true';
      else if (flagType === 'number') defaultValue = Number(valInput.value);
      else if (flagType === 'json') {
        try {
          defaultValue = JSON.parse(valInput.value);
        } catch {
          showToast('Invalid JSON syntax.', 'error');
          return;
        }
      } else {
        defaultValue = valInput.value;
      }

      await updateFlagSubmit(flagId, {
        enabled,
        default_value: defaultValue,
        description: desc || null,
        owner_team: team || null,
      });
    });
  }

  const confirmDelBtn = document.getElementById('btn-confirm-delete');
  if (confirmDelBtn) {
    confirmDelBtn.addEventListener('click', () => {
      const flagId = parseInt(confirmDelBtn.dataset.flagId, 10);
      const flagKey = confirmDelBtn.dataset.flagKey;
      deleteFlagSubmit(flagId, flagKey);
    });
  }

  const createEnvForm = document.getElementById('create-env-form');
  if (createEnvForm) {
    createEnvForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('new-env-name').value.trim();
      const desc = document.getElementById('new-env-desc').value.trim();
      if (name) await createEnvironmentApi(name, desc);
    });
  }

  document.querySelectorAll('.btn-switch-env-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      state.currentEnvId = parseInt(btn.dataset.envId, 10);
      closeModal();
      await loadFlags();
      renderApp();
    });
  });

  document.querySelectorAll('.btn-delete-env-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const envId = parseInt(btn.dataset.envId, 10);
      const envName = btn.dataset.envName;
      await deleteEnvironmentApi(envId, envName);
    });
  });

  // Milestone 3: User Groups Management Listeners
  const createGroupForm = document.getElementById('form-create-group');
  if (createGroupForm) {
    createGroupForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('new-group-name').value.trim();
      const desc = document.getElementById('new-group-desc').value.trim();
      if (name) await createGroupApi(name, desc);
    });
  }

  document.querySelectorAll('.form-add-group-member').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const groupId = parseInt(form.dataset.groupId, 10);
      const input = form.querySelector('.group-member-input');
      const userId = input ? input.value.trim() : '';
      if (groupId && userId) {
        await addGroupMemberApi(groupId, userId);
      }
    });
  });

  document.querySelectorAll('.btn-del-group').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const groupId = parseInt(btn.dataset.groupId, 10);
      const groupName = btn.dataset.groupName;
      if (confirm(`Delete user group '${groupName}'? This will remove group memberships.`)) {
        await deleteGroupApi(groupId, groupName);
      }
    });
  });

  // Milestone 3: Targeting & Rollout Studio Listeners
  const rolloutSlider = document.getElementById('rollout-slider');
  const sliderReadout = document.getElementById('slider-val-readout');
  if (rolloutSlider && sliderReadout) {
    rolloutSlider.addEventListener('input', (e) => {
      sliderReadout.textContent = `${e.target.value}%`;
    });
  }

  const saveRolloutBtn = document.getElementById('btn-save-rollout');
  if (saveRolloutBtn && rolloutSlider) {
    saveRolloutBtn.addEventListener('click', () => {
      const flagId = parseInt(saveRolloutBtn.dataset.flagId, 10);
      const percentage = parseInt(rolloutSlider.value, 10);
      updateRolloutSubmit(flagId, percentage);
    });
  }

  const toggleKillBtn = document.getElementById('btn-toggle-killswitch');
  if (toggleKillBtn) {
    toggleKillBtn.addEventListener('click', () => {
      const flagId = parseInt(toggleKillBtn.dataset.flagId, 10);
      const currentEnabled = toggleKillBtn.dataset.enabled === 'true';
      toggleKillSwitchSubmit(flagId, currentEnabled);
    });
  }

  const ruleTypeSelect = document.getElementById('rule-type-select');
  const ruleAttrRow = document.getElementById('rule-attr-row');
  const ruleValWrap = document.getElementById('rule-val-wrap');
  if (ruleTypeSelect && ruleValWrap) {
    ruleTypeSelect.addEventListener('change', (e) => {
      const val = e.target.value;
      if (val === 'attribute') {
        if (ruleAttrRow) ruleAttrRow.style.display = 'block';
        ruleValWrap.innerHTML = `<input type="text" id="rule-val-input" class="form-input" placeholder="Value to match (e.g. NZ, gold, 100)" required />`;
      } else if (val === 'group') {
        if (ruleAttrRow) ruleAttrRow.style.display = 'none';
        if (state.groups.length > 0) {
          const options = state.groups.map(g => `<option value="${escapeHtml(g.name)}">${escapeHtml(g.name)} (${g.member_count} members)</option>`).join('');
          ruleValWrap.innerHTML = `<select id="rule-val-input" class="form-select">${options}</select>`;
        } else {
          ruleValWrap.innerHTML = `<input type="text" id="rule-val-input" class="form-input" placeholder="Group name (e.g. beta_testers)" required />`;
        }
      } else {
        if (ruleAttrRow) ruleAttrRow.style.display = 'none';
        ruleValWrap.innerHTML = `<input type="text" id="rule-val-input" class="form-input" placeholder="User ID (e.g. vip_user, usr_101)" required />`;
      }
    });
  }

  const addRuleForm = document.getElementById('form-add-rule');
  if (addRuleForm && state.selectedFlag) {
    addRuleForm.addEventListener('submit', (e) => {
      e.preventDefault();
      const ruleType = document.getElementById('rule-type-select').value;
      const operator = document.getElementById('rule-op-select').value;
      const valEl = document.getElementById('rule-val-input');
      const rawVal = valEl ? valEl.value.trim() : '';
      const result = document.getElementById('rule-result-select').value === 'true';
      let attribute = 'user_id';
      if (ruleType === 'group') {
        attribute = 'group';
      } else if (ruleType === 'attribute') {
        const attrNameEl = document.getElementById('rule-attr-name');
        attribute = attrNameEl ? attrNameEl.value.trim() || 'attribute' : 'attribute';
      }

      addTargetingRuleSubmit(state.selectedFlag.id, {
        rule_type: ruleType,
        operator,
        attribute,
        value: rawVal,
        result,
        priority: state.selectedFlagRules.length,
        is_active: true,
      });
    });
  }

  document.querySelectorAll('.btn-del-rule').forEach((btn) => {
    btn.addEventListener('click', () => {
      const ruleId = parseInt(btn.dataset.ruleId, 10);
      if (state.selectedFlag) {
        deleteTargetingRuleSubmit(ruleId, state.selectedFlag.id);
      }
    });
  });

  const runSimBtn = document.getElementById('btn-run-sim');
  const simUserInput = document.getElementById('sim-user-id');
  const simCustomAttrs = document.getElementById('sim-custom-attrs');
  if (runSimBtn && simUserInput) {
    runSimBtn.addEventListener('click', () => {
      const userId = simUserInput.value.trim();
      if (!userId) {
        showToast('Please enter a User ID to evaluate.', 'error');
        return;
      }
      let customAttrs = null;
      const rawAttrs = simCustomAttrs?.value.trim();
      if (rawAttrs) {
        try {
          customAttrs = JSON.parse(rawAttrs);
        } catch {
          showToast('Invalid JSON format for custom attributes.', 'error');
          return;
        }
      }
      runLiveEvaluation(state.selectedFlag.id, userId, customAttrs);
    });
  }
}

function updateTabIndicator(tabsEl) {
  const container = tabsEl || document.getElementById('status-tabs-group');
  if (!container) return;
  let indicator = container.querySelector('.status-tab-indicator');
  if (!indicator) {
    indicator = document.createElement('span');
    indicator.className = 'status-tab-indicator';
    indicator.id = 'status-tab-indicator';
    container.prepend(indicator);
  }
  const activeBtn = container.querySelector('.status-tab-btn.active');
  if (activeBtn) {
    const cRect = container.getBoundingClientRect();
    const bRect = activeBtn.getBoundingClientRect();
    if (bRect.width > 0) {
      indicator.style.width = `${bRect.width}px`;
      indicator.style.transform = `translateX(${bRect.left - cRect.left}px)`;
      indicator.style.opacity = '1';
    }
  } else {
    indicator.style.opacity = '0';
  }
}

function updateFilteredCards() {
  const container = document.getElementById('flag-cards-container');
  if (!container) {
    renderApp();
    return;
  }
  container.style.opacity = '0.35';
  container.style.transform = 'translateY(4px)';
  setTimeout(() => {
    container.innerHTML = renderFlagCards();
    attachCardListeners();
    container.style.opacity = '1';
    container.style.transform = 'translateY(0)';
  }, 90);
}

window.addEventListener('resize', () => updateTabIndicator());

function renderApp() {
  const app = document.getElementById('app');
  if (!app) return;

  app.innerHTML = `
    <div class="app-wrapper">
      ${renderNavbar()}
      <main class="main-content">
        <header class="dashboard-header">
          <div class="header-title-area">
            <h1>Feature Flag Management</h1>
            <p class="header-subtitle">
              Runtime release controls, user targeting rules, and deterministic rollout allocation.
            </p>
          </div>
        </header>

        ${renderMetrics()}
        ${renderToolbar()}
        <div id="flag-cards-container" class="flag-cards-container">
          ${renderFlagCards()}
        </div>
      </main>
    </div>
  `;

  attachMainEventListeners();
  requestAnimationFrame(() => updateTabIndicator());
}

async function init() {
  applyTheme(state.theme);

  // Close any open modal with Escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && state.activeModal) closeModal();
  });

  // Instant restore cached user for immediate UI feedback
  const cachedUser = localStorage.getItem('ff_user');
  if (cachedUser) {
    try {
      state.user = JSON.parse(cachedUser);
    } catch {}
  }
  renderApp();

  await checkBackendHealth();
  if (state.token) {
    // Run profile check, environments, groups, and flags concurrently in parallel
    await Promise.all([fetchCurrentUser(), loadEnvironments(), loadGroups(), loadFlags()]);
  } else {
    await loadEnvironments();
  }
  renderApp();
}

init();






