/**
 * FlagPulse - Modern Feature Flag Management System Frontend
 * Covers Milestones 1 through Week 3:
 * - Architecture & Environments (Milestone 1)
 * - Full Authentication & Role Verification (Milestone 2)
 * - Complete Feature Flag CRUD, Validation, Real-Time Toggling & Metrics (Milestone 3)
 */

const API_BASE_URL = 'http://127.0.0.1:8000';

// Global Application State
const state = {
  token: localStorage.getItem('ff_auth_token') || null,
  user: null,
  flags: [],
  environments: [{ id: 1, name: 'Development', description: 'Default local environment' }],
  currentEnvId: 1,
  searchQuery: '',
  statusFilter: 'all', // 'all', 'enabled', 'disabled'
  typeFilter: 'all',   // 'all', 'boolean', 'string', 'number', 'json'
  activeModal: null,   // 'login', 'createFlag', 'editFlag', 'deleteFlag', 'snippet'
  selectedFlag: null,
  backendOnline: false,
};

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
      // Token expired or invalid
      logout();
      showToast('Session expired. Please log in again.', 'error');
      openModal('login');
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
    if (res.ok) {
      state.backendOnline = true;
    } else {
      state.backendOnline = false;
    }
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
  localStorage.setItem('ff_auth_token', data.access_token);
  await fetchCurrentUser();
  showToast(`Welcome back, ${state.user?.name || 'Developer'}!`, 'success');
  closeModal();
  await loadEnvironments();
  await loadFlags();
  renderApp();
}

async function registerUser(name, email, password, role = 'developer') {
  await apiRequest('/api/auth/register', {
    method: 'POST',
    body: JSON.stringify({ name, email, password, role }),
  });
  showToast('Account created successfully! Logging you in...', 'success');
  await loginUser(email, password);
}

function logout() {
  state.token = null;
  state.user = null;
  localStorage.removeItem('ff_auth_token');
  showToast('You have been logged out.', 'info');
  renderApp();
}

// ============================================================================
// Flag & Environment Services (Week 3)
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
    state.flags = [];
    return;
  }
  try {
    let query = `/api/v1/environments/${state.currentEnvId}/flags?skip=0&limit=200`;
    if (state.statusFilter === 'enabled') query += `&enabled=true`;
    if (state.statusFilter === 'disabled') query += `&enabled=false`;
    if (state.typeFilter !== 'all') query += `&flag_type=${state.typeFilter}`;
    if (state.searchQuery.trim()) query += `&search=${encodeURIComponent(state.searchQuery.trim())}`;

    const flags = await apiRequest(query);
    state.flags = Array.isArray(flags) ? flags : [];
  } catch (err) {
    showToast(`Failed to load flags: ${err.message}`, 'error');
  }
}

async function toggleFlagStatus(flagId, currentStatus) {
  try {
    const updated = await apiRequest(`/api/v1/flags/${flagId}`, {
      method: 'PUT',
      body: JSON.stringify({ enabled: !currentStatus }),
    });

    const index = state.flags.findIndex((f) => f.id === flagId);
    if (index !== -1) {
      state.flags[index] = updated;
    }
    showToast(
      `Flag '${updated.key}' is now ${updated.enabled ? 'ACTIVE (Enabled)' : 'INACTIVE (Disabled)'}.`,
      'success'
    );
    renderApp();
  } catch (err) {
    showToast(`Failed to toggle flag: ${err.message}`, 'error');
    renderApp();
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
    await loadFlags();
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
    await loadFlags();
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
    showToast(`Feature flag '${flagKey}' deleted successfully.`, 'success');
    closeModal();
    await loadFlags();
    renderApp();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

// ============================================================================
// Toast Notification System
// ============================================================================

function showToast(message, type = 'info') {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    <div class="toast-content">
      <span class="toast-title">${type.toUpperCase()}</span>
      <span class="toast-message">${escapeHtml(message)}</span>
    </div>
    <button class="toast-close" title="Close">✕</button>
  `;

  container.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add('show'));

  const closeBtn = toast.querySelector('.toast-close');
  const removeToast = () => {
    toast.classList.remove('show');
    setTimeout(() => toast.remove(), 300);
  };
  closeBtn.addEventListener('click', removeToast);
  setTimeout(removeToast, 4500);
}

// ============================================================================
// Modal System
// ============================================================================

function openModal(modalName, data = null) {
  state.activeModal = modalName;
  state.selectedFlag = data;
  renderModals();
}

function closeModal() {
  state.activeModal = null;
  state.selectedFlag = null;
  const backdrop = document.getElementById('modal-backdrop');
  if (backdrop) {
    backdrop.classList.remove('open');
  }
}

// ============================================================================
// HTML Helpers
// ============================================================================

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
    showToast(`Copied '${text}' to clipboard!`, 'info');
  });
}

// ============================================================================
// UI Renderers
// ============================================================================

function renderNavbar() {
  const envOptions = state.environments
    .map(
      (e) =>
        `<option value="${e.id}" ${e.id === state.currentEnvId ? 'selected' : ''}>${escapeHtml(
          e.name
        )}</option>`
    )
    .join('');

  const authSection = state.user
    ? `
      <div class="user-profile-badge">
        <div class="user-avatar">${escapeHtml(state.user.name.charAt(0).toUpperCase())}</div>
        <div class="user-details">
          <span class="user-name">${escapeHtml(state.user.name)}</span>
          <span class="user-role-badge">${escapeHtml(state.user.role)}</span>
        </div>
      </div>
      <button class="btn btn-secondary btn-sm" id="btn-logout" title="Sign Out">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
        Logout
      </button>
    `
    : `
      <button class="btn btn-primary btn-sm" id="btn-open-login">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"></path><polyline points="10 17 15 12 10 7"></polyline><line x1="15" y1="12" x2="3" y2="12"></line></svg>
        Sign In / Register
      </button>
    `;

  return `
    <nav class="navbar">
      <div class="nav-container">
        <a href="#" class="brand-section">
          <div class="brand-logo-icon">⚡</div>
          <div class="brand-title-wrap">
            <span class="brand-title">Feature Flag Management</span>
            <span class="brand-subtitle">Release Control Assistant</span>
          </div>
        </a>

        <div class="nav-center">
          <div class="health-status-badge">
            <span class="health-pulse"></span>
            <span>${state.backendOnline ? 'Backend Online (v1.0.0)' : 'Connecting to API...'}</span>
          </div>
        </div>

        <div class="nav-actions">
          <div class="env-selector-wrap" style="display: flex; align-items: center; gap: 0.5rem;">
            <span class="env-selector-label">Env:</span>
            <select class="env-select" id="env-selector">
              ${envOptions}
            </select>
            <button class="btn btn-secondary btn-sm" id="btn-open-manage-envs" title="Manage Environments" style="padding: 0.35rem 0.65rem; font-size: 0.8rem; display: flex; align-items: center; gap: 0.35rem;">
              <span>🌐</span> Manage Envs
            </button>
          </div>
          ${authSection}
        </div>
      </div>
    </nav>
  `;
}

function renderMetrics() {
  const totalFlags = state.flags.length;
  const activeFlags = state.flags.filter((f) => f.enabled).length;
  const activeRate = totalFlags ? Math.round((activeFlags / totalFlags) * 100) : 0;
  const teams = new Set(state.flags.map((f) => f.owner_team).filter(Boolean)).size;

  return `
    <div class="metrics-grid">
      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Total Feature Flags</span>
          <div class="metric-icon-wrap">🚩</div>
        </div>
        <div class="metric-value">${totalFlags}</div>
        <div class="metric-footer">
          <span class="metric-badge-up">✓ Active</span> across ${state.environments.length} environments
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Active / Live Flags</span>
          <div class="metric-icon-wrap" style="color: var(--emerald);">⚡</div>
        </div>
        <div class="metric-value" style="color: var(--emerald);">${activeFlags}</div>
        <div class="metric-footer">
          <span>${activeRate}% of flags currently enabled</span>
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Current Environment</span>
          <div class="metric-icon-wrap" style="color: var(--accent-cyan);">🌐</div>
        </div>
        <div class="metric-value" style="font-size: 1.5rem; text-transform: capitalize;">
          ${escapeHtml(state.environments.find((e) => e.id === state.currentEnvId)?.name || 'Development')}
        </div>
        <div class="metric-footer">
          <span>PostgreSQL Isolation Schema</span>
        </div>
      </div>

      <div class="metric-card">
        <div class="metric-header">
          <span class="metric-label">Active Teams</span>
          <div class="metric-icon-wrap" style="color: var(--amber);">👥</div>
        </div>
        <div class="metric-value" style="color: var(--amber);">${teams || 1}</div>
        <div class="metric-footer">
          <span>Ownership distribution</span>
        </div>
      </div>
    </div>
  `;
}

function renderToolbar() {
  return `
    <div class="toolbar-card">
      <div class="toolbar-top-row">
        <div class="search-box">
          <svg class="search-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
          <input
            type="text"
            id="search-flags-input"
            class="search-input"
            placeholder="Search by flag key, description, or owner team..."
            value="${escapeHtml(state.searchQuery)}"
          />
        </div>

        <div class="filter-controls-group">
          <div class="status-tabs">
            <button class="status-tab-btn ${state.statusFilter === 'all' ? 'active' : ''}" data-filter="all">All</button>
            <button class="status-tab-btn ${state.statusFilter === 'enabled' ? 'active' : ''}" data-filter="enabled">Active</button>
            <button class="status-tab-btn ${state.statusFilter === 'disabled' ? 'active' : ''}" data-filter="disabled">Inactive</button>
          </div>

          <select id="type-filter-select" class="select-filter">
            <option value="all" ${state.typeFilter === 'all' ? 'selected' : ''}>All Types</option>
            <option value="boolean" ${state.typeFilter === 'boolean' ? 'selected' : ''}>Boolean</option>
            <option value="string" ${state.typeFilter === 'string' ? 'selected' : ''}>String</option>
            <option value="number" ${state.typeFilter === 'number' ? 'selected' : ''}>Number</option>
            <option value="json" ${state.typeFilter === 'json' ? 'selected' : ''}>JSON</option>
          </select>

          <button id="btn-refresh-flags" class="btn btn-secondary btn-icon" title="Refresh Flags">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M23 4v6h-6"></path><path d="M1 20v-6h6"></path><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>
          </button>

          <button id="btn-create-flag-trigger" class="btn btn-primary">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>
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
        <div class="empty-icon">🔒</div>
        <h2 class="empty-title">Authentication Required</h2>
        <p class="empty-desc">
          Sign in to access your team's feature flags, configure runtime values, and safely release new product capabilities.
        </p>
        <button class="btn btn-primary" id="btn-cta-login">
          Sign In / Create Account
        </button>
      </div>
    `;
  }

  if (state.flags.length === 0) {
    return `
      <div class="empty-state-card">
        <div class="empty-icon">🚩</div>
        <h2 class="empty-title">No Feature Flags Found</h2>
        <p class="empty-desc">
          No feature flags match your current filter settings in this environment. Create your first flag or adjust the search query.
        </p>
        <button class="btn btn-primary" id="btn-empty-create-flag">
          + Create New Feature Flag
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

  return `
    <div class="flag-card" data-flag-id="${flag.id}">
      <div>
        <div class="flag-card-header">
          <div class="flag-key-wrap">
            <span class="flag-key">${escapeHtml(flag.key)}</span>
            <button class="btn-copy-key" id="copy-btn-${flag.id}" title="Copy Flag Key" data-copy-key="${escapeHtml(flag.key)}">
              📋
            </button>
          </div>

          <!-- Real-Time Interactive Toggle Switch -->
          <label class="switch-container" title="Click to instantly toggle flag">
            <input
              type="checkbox"
              class="switch-input flag-status-toggle"
              data-flag-id="${flag.id}"
              data-current-status="${flag.enabled}"
              ${flag.enabled ? 'checked' : ''}
            />
            <span class="switch-slider"></span>
          </label>
        </div>

        <p class="flag-description">${escapeHtml(flag.description || 'No description provided.')}</p>

        <div class="flag-badges-row">
          <span class="badge badge-${flag.type}">${flag.type}</span>
          ${flag.owner_team ? `<span class="badge badge-team">👥 ${escapeHtml(flag.owner_team)}</span>` : ''}
          <span class="badge badge-env">🌐 Env #${flag.environment_id}</span>
        </div>

        <div class="flag-value-preview">
          <span class="flag-value-label">Default Value</span>
          <span class="flag-value-content" title="${escapeHtml(valueDisplay)}">${escapeHtml(valueDisplay)}</span>
        </div>
      </div>

      <div class="flag-card-actions">
        <button class="btn btn-ghost btn-sm btn-view-snippet" data-flag-id="${flag.id}">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="16 18 22 12 16 6"></polyline><polyline points="8 6 2 12 8 18"></polyline></svg>
          SDK Snippet
        </button>

        <div class="flag-action-buttons">
          <button class="btn btn-secondary btn-sm btn-edit-flag" data-flag-id="${flag.id}">
            Edit
          </button>
          <button class="btn btn-danger btn-sm btn-delete-flag" data-flag-id="${flag.id}" data-flag-key="${escapeHtml(flag.key)}">
            Delete
          </button>
        </div>
      </div>
    </div>
  `;
}

// ============================================================================
// Modal Renderers
// ============================================================================

function renderModals() {
  let backdrop = document.getElementById('modal-backdrop');
  if (!backdrop) {
    backdrop = document.createElement('div');
    backdrop.id = 'modal-backdrop';
    backdrop.className = 'modal-backdrop';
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
  }

  backdrop.innerHTML = `<div class="modal-container">${content}</div>`;
  requestAnimationFrame(() => backdrop.classList.add('open'));
  attachModalListeners();
}

function renderManageEnvsModal() {
  const envList = state.environments
    .map((e) => {
      const isCurrent = e.id === state.currentEnvId;
      const flagsCount = e.flags_count !== undefined ? e.flags_count : (state.flags.filter(f => f.environment_id === e.id).length);
      return `
        <div class="env-list-card" style="display: flex; align-items: center; justify-content: space-between; padding: 0.85rem 1rem; border-radius: var(--radius-md); border: 1px solid var(--border-color); background: var(--bg-card); margin-bottom: 0.75rem;">
          <div style="display: flex; flex-direction: column; gap: 0.2rem;">
            <div style="display: flex; align-items: center; gap: 0.5rem;">
              <strong style="color: var(--text-main); font-size: 0.95rem;">${escapeHtml(e.name)}</strong>
              ${isCurrent ? `<span style="font-size: 0.7rem; padding: 0.15rem 0.5rem; background: rgba(16, 185, 129, 0.15); color: var(--emerald); border-radius: 999px; font-weight: 600;">● Active</span>` : ''}
              <span style="font-size: 0.72rem; padding: 0.15rem 0.5rem; background: rgba(59, 130, 246, 0.12); color: var(--accent-cyan); border-radius: 999px; font-weight: 500;">
                ${flagsCount} flag${flagsCount === 1 ? '' : 's'}
              </span>
            </div>
            <p style="font-size: 0.8rem; color: var(--text-muted); margin: 0;">${escapeHtml(e.description || 'No description provided.')}</p>
          </div>
          <div style="display: flex; align-items: center; gap: 0.5rem;">
            ${
              !isCurrent
                ? `<button class="btn btn-secondary btn-sm btn-switch-env-btn" data-env-id="${e.id}">Switch</button>`
                : ''
            }
            <button class="btn btn-danger btn-sm btn-delete-env-btn" data-env-id="${e.id}" data-env-name="${escapeHtml(e.name)}" title="Delete environment (safeguarded if flags exist)">
              🗑️
            </button>
          </div>
        </div>
      `;
    })
    .join('');

  return `
    <div class="modal-header">
      <div style="display: flex; align-items: center; gap: 0.5rem;">
        <span style="font-size: 1.25rem;">🌐</span>
        <h3 class="modal-title">Environment Management (FreshKart)</h3>
      </div>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <div class="modal-body" style="max-height: 75vh; overflow-y: auto;">
      <p style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 1rem;">
        Manage deployment environments and associate feature flags with their respective environments (Development, Staging, Production).
      </p>

      <div style="margin-bottom: 1.5rem;">
        <label class="form-label" style="font-size: 0.85rem; margin-bottom: 0.5rem;">Available Environments (${state.environments.length})</label>
        <div>${envList}</div>
      </div>

      <div style="border-top: 1px solid var(--border-color); padding-top: 1.25rem;">
        <h4 style="font-size: 0.95rem; color: var(--text-main); margin-bottom: 0.75rem;">+ Create New Environment</h4>
        <form id="create-env-form">
          <div class="form-group" style="margin-bottom: 0.85rem;">
            <label class="form-label">Environment Name <span class="required">*</span></label>
            <input type="text" id="new-env-name" class="form-input" required placeholder="e.g. Staging, Production, QA-India" pattern="^[a-zA-Z0-9_\\-\\s]+$" />
            <div class="form-hint">Unique environment identifier name.</div>
          </div>
          <div class="form-group" style="margin-bottom: 0.85rem;">
            <label class="form-label">Description</label>
            <input type="text" id="new-env-desc" class="form-input" placeholder="e.g. Pre-release validation for FreshKart" />
          </div>
          <button type="submit" class="btn btn-primary btn-sm" style="display: flex; align-items: center; gap: 0.4rem;">
            <span>+</span> Create Environment
          </button>
        </form>
      </div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn btn-secondary modal-close-btn">Close</button>
    </div>
  `;
}

function renderLoginModal() {
  return `
    <div class="modal-header">
      <h3 class="modal-title">Authentication & Developer Access</h3>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <div class="modal-body">
      <div class="status-tabs" style="width: 100%; margin-bottom: 1.5rem;">
        <button class="status-tab-btn active" id="tab-btn-signin" style="flex: 1;">Sign In</button>
        <button class="status-tab-btn" id="tab-btn-signup" style="flex: 1;">Register Account</button>
      </div>

      <!-- Quick 1-Click Demo Access -->
      <div style="background: rgba(22, 163, 74, 0.08); border: 1px dashed var(--primary); padding: 0.85rem 1rem; border-radius: var(--radius-md); margin-bottom: 1.25rem; display: flex; align-items: center; justify-content: space-between;">
        <div>
          <strong style="color: var(--text-main); font-size: 0.85rem;">Quick Demo Access</strong>
          <p style="font-size: 0.75rem; color: var(--text-muted);">Log in immediately with pre-configured developer credentials.</p>
        </div>
        <button class="btn btn-primary btn-sm" id="btn-quick-demo-login">1-Click Login</button>
      </div>

      <!-- Sign In Form -->
      <form id="signin-form">
        <div class="form-group">
          <label class="form-label">Email Address <span class="required">*</span></label>
          <input type="email" id="login-email" class="form-input" required placeholder="admin@example.com" value="admin@example.com" />
        </div>
        <div class="form-group">
          <label class="form-label">Password <span class="required">*</span></label>
          <input type="password" id="login-password" class="form-input" required placeholder="••••••••••••" value="Password123!" />
        </div>
        <button type="submit" class="btn btn-primary" style="width: 100%; margin-top: 0.5rem;">
          Sign In to Dashboard
        </button>
      </form>

      <!-- Register Form -->
      <form id="signup-form" style="display: none;">
        <div class="form-group">
          <label class="form-label">Full Name <span class="required">*</span></label>
          <input type="text" id="reg-name" class="form-input" required placeholder="Bharath Kumar" />
        </div>
        <div class="form-group">
          <label class="form-label">Work Email <span class="required">*</span></label>
          <input type="email" id="reg-email" class="form-input" required placeholder="bharath@company.com" />
        </div>
        <div class="form-group">
          <label class="form-label">Password (min 8 chars) <span class="required">*</span></label>
          <input type="password" id="reg-password" class="form-input" required placeholder="Choose a secure password" />
        </div>
        <div class="form-group">
          <label class="form-label">Role</label>
          <select id="reg-role" class="form-select">
            <option value="developer">Developer</option>
            <option value="admin">Administrator</option>
            <option value="product_manager">Product Manager</option>
          </select>
        </div>
        <button type="submit" class="btn btn-primary" style="width: 100%; margin-top: 0.5rem;">
          Create New Account
        </button>
      </form>
    </div>
  `;
}

function renderCreateFlagModal() {
  const envOptions = state.environments
    .map(
      (e) =>
        `<option value="${e.id}" ${e.id === state.currentEnvId ? 'selected' : ''}>${escapeHtml(
          e.name
        )}</option>`
    )
    .join('');

  return `
    <div class="modal-header">
      <h3 class="modal-title">Create New Feature Flag</h3>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <form id="create-flag-form">
      <div class="modal-body">
        <div class="form-group">
          <label class="form-label">Flag Key <span class="required">*</span></label>
          <input
            type="text"
            id="create-flag-key"
            class="form-input"
            required
            pattern="^[a-zA-Z0-9_\\-\\.]+$"
            placeholder="e.g. beta_checkout_redesign"
          />
          <div class="form-hint">Alphanumeric, underscores, hyphens, and dots allowed.</div>
        </div>

        <div class="form-group">
          <label class="form-label">Environment <span class="required">*</span></label>
          <select id="create-flag-env" class="form-select">
            ${envOptions}
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Data Type <span class="required">*</span></label>
          <div class="type-segmented-bar">
            <label class="type-radio-label">
              <input type="radio" name="flag-type" value="boolean" checked />
              <div class="type-radio-box">Boolean</div>
            </label>
            <label class="type-radio-label">
              <input type="radio" name="flag-type" value="string" />
              <div class="type-radio-box">String</div>
            </label>
            <label class="type-radio-label">
              <input type="radio" name="flag-type" value="number" />
              <div class="type-radio-box">Number</div>
            </label>
            <label class="type-radio-label">
              <input type="radio" name="flag-type" value="json" />
              <div class="type-radio-box">JSON</div>
            </label>
          </div>
        </div>

        <!-- Dynamic Value Input Container -->
        <div class="form-group" id="dynamic-value-group">
          <label class="form-label">Default Value <span class="required">*</span></label>
          <select id="create-flag-val-boolean" class="form-select">
            <option value="true">True (Enabled)</option>
            <option value="false">False (Disabled)</option>
          </select>
          <input type="text" id="create-flag-val-string" class="form-input" style="display: none;" placeholder="e.g. modern_v2" />
          <input type="number" id="create-flag-val-number" class="form-input" style="display: none;" placeholder="e.g. 50" />
          <textarea id="create-flag-val-json" class="form-textarea" style="display: none; font-family: var(--font-mono); font-size: 0.82rem;" placeholder='{"max_items": 10, "provider": "stripe"}'></textarea>
        </div>

        <div class="form-group">
          <label class="form-label">Initial State</label>
          <label class="switch-container" style="gap: 0.75rem;">
            <input type="checkbox" id="create-flag-enabled" class="switch-input" checked />
            <span class="switch-slider"></span>
            <span style="font-size: 0.85rem; color: var(--text-main);">Enable immediately upon creation</span>
          </label>
        </div>

        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea id="create-flag-desc" class="form-textarea" placeholder="Explain what functionality this feature flag controls..."></textarea>
        </div>

        <div class="form-group">
          <label class="form-label">Owner Team</label>
          <input type="text" id="create-flag-team" class="form-input" placeholder="e.g. Frontend UI, Core Platform" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-secondary modal-close-btn">Cancel</button>
        <button type="submit" class="btn btn-primary">Create Feature Flag</button>
      </div>
    </form>
  `;
}

function renderEditFlagModal(flag) {
  if (!flag) return '';
  const valueDisplay =
    typeof flag.default_value === 'object'
      ? JSON.stringify(flag.default_value, null, 2)
      : String(flag.default_value);

  return `
    <div class="modal-header">
      <h3 class="modal-title">Edit Flag: ${escapeHtml(flag.key)}</h3>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <form id="edit-flag-form" data-flag-id="${flag.id}" data-flag-type="${flag.type}">
      <div class="modal-body">
        <div class="form-group">
          <label class="form-label">Flag Key (Read-Only)</label>
          <input type="text" class="form-input" value="${escapeHtml(flag.key)}" disabled style="opacity: 0.7;" />
        </div>

        <div class="form-group">
          <label class="form-label">Operational State</label>
          <label class="switch-container" style="gap: 0.75rem;">
            <input type="checkbox" id="edit-flag-enabled" class="switch-input" ${flag.enabled ? 'checked' : ''} />
            <span class="switch-slider"></span>
            <span style="font-size: 0.85rem; color: var(--text-main);">Flag is ${flag.enabled ? 'Enabled' : 'Disabled'}</span>
          </label>
        </div>

        <div class="form-group">
          <label class="form-label">Default Value (${flag.type}) <span class="required">*</span></label>
          ${
            flag.type === 'boolean'
              ? `
            <select id="edit-flag-value" class="form-select">
              <option value="true" ${flag.default_value === true ? 'selected' : ''}>True</option>
              <option value="false" ${flag.default_value === false ? 'selected' : ''}>False</option>
            </select>
          `
              : flag.type === 'number'
              ? `
            <input type="number" id="edit-flag-value" class="form-input" value="${flag.default_value}" required />
          `
              : flag.type === 'json'
              ? `
            <textarea id="edit-flag-value" class="form-textarea" style="font-family: var(--font-mono); font-size: 0.82rem;" required>${escapeHtml(
                  valueDisplay
                )}</textarea>
          `
              : `
            <input type="text" id="edit-flag-value" class="form-input" value="${escapeHtml(
                  valueDisplay
                )}" required />
          `
          }
        </div>

        <div class="form-group">
          <label class="form-label">Description</label>
          <textarea id="edit-flag-desc" class="form-textarea">${escapeHtml(flag.description || '')}</textarea>
        </div>

        <div class="form-group">
          <label class="form-label">Owner Team</label>
          <input type="text" id="edit-flag-team" class="form-input" value="${escapeHtml(flag.owner_team || '')}" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-secondary modal-close-btn">Cancel</button>
        <button type="submit" class="btn btn-primary">Save Changes</button>
      </div>
    </form>
  `;
}

function renderDeleteFlagModal(flag) {
  if (!flag) return '';
  return `
    <div class="modal-header">
      <h3 class="modal-title" style="color: var(--rose);">Delete Feature Flag</h3>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <div class="modal-body">
      <p style="font-size: 0.95rem; color: var(--text-main); margin-bottom: 1rem;">
        Are you sure you want to permanently delete flag: <strong style="font-family: var(--font-mono); color: var(--text-main);">${escapeHtml(flag.key)}</strong>?
      </p>
      <div style="background: rgba(244, 63, 94, 0.08); border-left: 3px solid var(--rose); padding: 0.85rem; border-radius: var(--radius-sm); font-size: 0.82rem; color: var(--rose);">
        <strong>Warning:</strong> Deleting this flag removes it from environment ID <strong>${flag.environment_id}</strong>. Any applications querying this flag key will immediately fallback to their local code defaults.
      </div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn btn-secondary modal-close-btn">Cancel</button>
      <button type="button" id="btn-confirm-delete" class="btn btn-danger" data-flag-id="${flag.id}" data-flag-key="${escapeHtml(flag.key)}">
        Yes, Delete Flag
      </button>
    </div>
  `;
}

function renderSnippetModal(flag) {
  if (!flag) return '';
  const pythonCode = `import requests

# Evaluate '${flag.key}' from Python Backend
response = requests.get(
    "http://127.0.0.1:8000/api/v1/flags/${flag.id}",
    headers={"Authorization": "Bearer <YOUR_JWT_TOKEN>"}
)
flag_config = response.json()
if flag_config.get("enabled"):
    print("Feature '${flag.key}' is ENABLED! Value:", flag_config.get("default_value"))
else:
    print("Feature '${flag.key}' is DISABLED.")
`;

  const jsCode = `// Evaluate '${flag.key}' in Modern JavaScript / Node.js
const res = await fetch('http://127.0.0.1:8000/api/v1/flags/${flag.id}', {
  headers: { 'Authorization': 'Bearer ' + token }
});
const flag = await res.json();
if (flag.enabled) {
  console.log('Execute modern feature variant:', flag.default_value);
}
`;

  return `
    <div class="modal-header">
      <h3 class="modal-title">SDK Integration Snippet: ${escapeHtml(flag.key)}</h3>
      <button class="btn btn-ghost btn-icon modal-close-btn">✕</button>
    </div>
    <div class="modal-body">
      <p style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 1rem;">
        Integrate dynamic evaluation directly into your services using these lightweight code snippets:
      </p>

      <label class="form-label">Python (Requests)</label>
      <div class="code-block" style="margin-bottom: 1.25rem;">
        <pre><code>${escapeHtml(pythonCode)}</code></pre>
      </div>

      <label class="form-label">JavaScript (Fetch / Async)</label>
      <div class="code-block">
        <pre><code>${escapeHtml(jsCode)}</code></pre>
      </div>
    </div>
    <div class="modal-footer">
      <button type="button" class="btn btn-primary modal-close-btn">Close</button>
    </div>
  `;
}

// ============================================================================
// Event Listeners & Interactions
// ============================================================================

function attachModalListeners() {
  const backdrop = document.getElementById('modal-backdrop');
  if (!backdrop) return;

  // Close modal clicks
  backdrop.querySelectorAll('.modal-close-btn').forEach((btn) => {
    btn.addEventListener('click', closeModal);
  });

  backdrop.addEventListener('click', (e) => {
    if (e.target === backdrop) closeModal();
  });

  // Handle Manage Envs modal events
  const createEnvForm = document.getElementById('create-env-form');
  if (createEnvForm) {
    createEnvForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('new-env-name').value.trim();
      const desc = document.getElementById('new-env-desc').value.trim();
      await createEnvironmentApi(name, desc);
    });
  }

  backdrop.querySelectorAll('.btn-switch-env-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const envId = parseInt(btn.dataset.envId, 10);
      state.currentEnvId = envId;
      await loadFlags();
      renderApp();
      closeModal();
      showToast(`Switched active environment to '${state.environments.find(e => e.id === envId)?.name}'.`, 'info');
    });
  });

  backdrop.querySelectorAll('.btn-delete-env-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const envId = parseInt(btn.dataset.envId, 10);
      const envName = btn.dataset.envName;
      await deleteEnvironmentApi(envId, envName);
    });
  });

  // Auth Modal Tabs
  const signinTab = document.getElementById('tab-btn-signin');
  const signupTab = document.getElementById('tab-btn-signup');
  const signinForm = document.getElementById('signin-form');
  const signupForm = document.getElementById('signup-form');

  if (signinTab && signupTab) {
    signinTab.addEventListener('click', () => {
      signinTab.classList.add('active');
      signupTab.classList.remove('active');
      signinForm.style.display = 'block';
      signupForm.style.display = 'none';
    });
    signupTab.addEventListener('click', () => {
      signupTab.classList.add('active');
      signinTab.classList.remove('active');
      signinForm.style.display = 'none';
      signupForm.style.display = 'block';
    });
  }

  // Quick Demo Login
  const demoBtn = document.getElementById('btn-quick-demo-login');
  if (demoBtn) {
    demoBtn.addEventListener('click', async () => {
      try {
        await loginUser('admin@example.com', 'Password123!');
      } catch {
        // If demo user doesn't exist yet, register and login
        await registerUser('Lead Admin', 'admin@example.com', 'Password123!', 'admin');
      }
    });
  }

  // Handle Login Submit
  if (signinForm) {
    signinForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const email = document.getElementById('login-email').value;
      const pass = document.getElementById('login-password').value;
      try {
        await loginUser(email, pass);
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  // Handle Register Submit
  if (signupForm) {
    signupForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('reg-name').value;
      const email = document.getElementById('reg-email').value;
      const pass = document.getElementById('reg-password').value;
      const role = document.getElementById('reg-role').value;
      try {
        await registerUser(name, email, pass, role);
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  // Create Flag Form - Dynamic Input Swapping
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
      const desc = document.getElementById('create-flag-desc').value.trim();
      const team = document.getElementById('create-flag-team').value.trim();

      let defaultValue;
      if (type === 'boolean') {
        defaultValue = valBool.value === 'true';
      } else if (type === 'string') {
        defaultValue = valStr.value;
      } else if (type === 'number') {
        defaultValue = Number(valNum.value);
        if (isNaN(defaultValue)) {
          showToast('Please enter a valid numeric value.', 'error');
          return;
        }
      } else if (type === 'json') {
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
        description: desc || null,
        owner_team: team || null,
      });
    });
  }

  // Edit Flag Form Submit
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
      if (flagType === 'boolean') {
        defaultValue = valInput.value === 'true';
      } else if (flagType === 'number') {
        defaultValue = Number(valInput.value);
      } else if (flagType === 'json') {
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

  // Confirm Delete
  const confirmDelBtn = document.getElementById('btn-confirm-delete');
  if (confirmDelBtn) {
    confirmDelBtn.addEventListener('click', () => {
      const flagId = parseInt(confirmDelBtn.dataset.flagId, 10);
      const flagKey = confirmDelBtn.dataset.flagKey;
      deleteFlagSubmit(flagId, flagKey);
    });
  }
}

function attachMainEventListeners() {
  // Environment selector
  const envSelect = document.getElementById('env-selector');
  if (envSelect) {
    envSelect.addEventListener('change', async (e) => {
      state.currentEnvId = parseInt(e.target.value, 10);
      await loadFlags();
      renderApp();
    });
  }

  // Manage Environments trigger
  const manageEnvsBtn = document.getElementById('btn-open-manage-envs');
  if (manageEnvsBtn) {
    manageEnvsBtn.addEventListener('click', () => {
      if (!state.token) {
        openModal('login');
      } else {
        openModal('manageEnvs');
      }
    });
  }

  // Logout button
  const logoutBtn = document.getElementById('btn-logout');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', logout);
  }

  // Login trigger
  const openLoginBtn = document.getElementById('btn-open-login');
  if (openLoginBtn) {
    openLoginBtn.addEventListener('click', () => openModal('login'));
  }

  const ctaLoginBtn = document.getElementById('btn-cta-login');
  if (ctaLoginBtn) {
    ctaLoginBtn.addEventListener('click', () => openModal('login'));
  }

  // Search input with debounce
  const searchInput = document.getElementById('search-flags-input');
  if (searchInput) {
    let debounceTimer;
    searchInput.addEventListener('input', (e) => {
      clearTimeout(debounceTimer);
      state.searchQuery = e.target.value;
      debounceTimer = setTimeout(async () => {
        await loadFlags();
        renderApp();
      }, 250);
    });
  }

  // Status Filter Tabs
  document.querySelectorAll('.status-tab-btn[data-filter]').forEach((tab) => {
    tab.addEventListener('click', async (e) => {
      state.statusFilter = e.target.dataset.filter;
      await loadFlags();
      renderApp();
    });
  });

  // Type Filter Select
  const typeFilter = document.getElementById('type-filter-select');
  if (typeFilter) {
    typeFilter.addEventListener('change', async (e) => {
      state.typeFilter = e.target.value;
      await loadFlags();
      renderApp();
    });
  }

  // Refresh button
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

  // Create flag triggers
  const createTrigger = document.getElementById('btn-create-flag-trigger');
  if (createTrigger) {
    createTrigger.addEventListener('click', () => {
      if (!state.token) {
        openModal('login');
      } else {
        openModal('createFlag');
      }
    });
  }

  const emptyCreateTrigger = document.getElementById('btn-empty-create-flag');
  if (emptyCreateTrigger) {
    emptyCreateTrigger.addEventListener('click', () => openModal('createFlag'));
  }

  // Real-Time Status Toggle on cards
  document.querySelectorAll('.flag-status-toggle').forEach((toggle) => {
    toggle.addEventListener('change', (e) => {
      const flagId = parseInt(e.target.dataset.flagId, 10);
      const currentStatus = e.target.dataset.currentStatus === 'true';
      toggleFlagStatus(flagId, currentStatus);
    });
  });

  // Copy Key buttons
  document.querySelectorAll('.btn-copy-key').forEach((btn) => {
    btn.addEventListener('click', () => {
      const key = btn.dataset.copyKey;
      copyToClipboard(key, btn.id);
    });
  });

  // Edit Flag buttons
  document.querySelectorAll('.btn-edit-flag').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.flags.find((f) => f.id === flagId);
      if (flag) openModal('editFlag', flag);
    });
  });

  // Delete Flag buttons
  document.querySelectorAll('.btn-delete-flag').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.flags.find((f) => f.id === flagId);
      if (flag) openModal('deleteFlag', flag);
    });
  });

  // View SDK Snippet buttons
  document.querySelectorAll('.btn-view-snippet').forEach((btn) => {
    btn.addEventListener('click', () => {
      const flagId = parseInt(btn.dataset.flagId, 10);
      const flag = state.flags.find((f) => f.id === flagId);
      if (flag) openModal('snippet', flag);
    });
  });
}

function renderApp() {
  const app = document.getElementById('app');
  if (!app) return;

  app.innerHTML = `
    <div class="app-wrapper">
      ${renderNavbar()}
      <main class="main-content">
        <header class="hero-header">
          <div class="hero-title-area">
            <h1>Feature Flag Management</h1>
            <p class="hero-subtitle">
              Dynamic runtime evaluation, instant rollouts, and targeting controls backed by PostgreSQL.
            </p>
          </div>
        </header>

        ${renderMetrics()}
        ${renderToolbar()}
        ${renderFlagCards()}
      </main>
    </div>
  `;

  attachMainEventListeners();
}

// ============================================================================
// Application Bootstrapping
// ============================================================================

async function init() {
  await checkBackendHealth();
  if (state.token) {
    await fetchCurrentUser();
  }
  await loadEnvironments();
  if (state.token) {
    await loadFlags();
  }
  renderApp();
}

init();
