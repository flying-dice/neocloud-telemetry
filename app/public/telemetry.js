import './uikit.js';
import { OperatorLogs, levels, logKey } from './operator-logs.js';

const byId = id => document.getElementById(id);
const workspace = byId('workspace');
const logsPane = byId('logs-pane');
const detailPane = byId('detail-pane');
const list = byId('log-list');
const listScroll = byId('list-scroll');
const search = byId('log-search');
const severity = byId('severity-filter');
const writer = byId('writer-filter');
const detail = byId('log-detail');
const copy = byId('copy-details');
const wide = matchMedia('(width >= 900px)');
const compact = matchMedia('(width < 700px)');
const store = new OperatorLogs(render);
const rows = new Map();
let view = 'logs';
let selection = null;
let renderedSelection;
let copyTimer;
let copyGeneration = 0;
let pollTimer;
let availableWriters = '';
let restoreListScroll = 0;

const titleCase = value => value[0].toUpperCase() + value.slice(1);
const timestamp = line => new Date(line.at * 1000).toISOString();

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function timeFor(line, compactTime) {
  const iso = timestamp(line);
  const time = element('time', compactTime ? iso.slice(11, 23) : iso.replace('T', ' ').replace('Z', ' UTC'));
  time.dateTime = iso;
  if (compactTime) time.title = iso.replace('T', ' ').replace('Z', ' UTC');
  return time;
}

function createRow(line) {
  const item = document.createElement('li');
  const row = element('button', '', 'log-row');
  row.type = 'button';
  row.tabIndex = 0;
  row.dataset.testid = 'log-row';
  row.dataset.logId = line.id;
  row.dataset.writer = line.app;
  row.dataset.level = line.level;
  const meta = element('span', '', 'row-meta');
  meta.append(element('span', titleCase(line.level), 'level'), ' · ', line.app);
  row.append(element('span', line.message, 'row-message'), meta, timeFor(line, true));
  row.addEventListener('click', () => {
    restoreListScroll = listScroll.scrollTop;
    selection = logKey(line);
    workspace.classList.add('show-detail');
    resetCopy();
    render();
    if (compact.matches) byId('detail-title').focus();
  });
  item.append(row);
  return item;
}

function syncRows(records) {
  const oldScroll = listScroll.scrollTop;
  const position = listScroll.getBoundingClientRect().top;
  const anchor = oldScroll > 0
    ? Array.from(list.children).find(item => item.getBoundingClientRect().bottom > position)
    : undefined;
  const anchorTop = anchor?.getBoundingClientRect().top;
  announceRead();
  const visibleKeys = new Set(records.map(logKey));
  for (const [key, item] of rows) {
    if (visibleKeys.has(key)) continue;
    item.remove();
    rows.delete(key);
  }
  let cursor = list.firstElementChild;
  for (const line of records) {
    const key = logKey(line);
    let item = rows.get(key);
    if (!item) {
      item = createRow(line);
      rows.set(key, item);
    }
    if (key === selection) item.firstElementChild.setAttribute('aria-current', 'true');
    else item.firstElementChild.removeAttribute('aria-current');
    if (item === cursor) cursor = cursor.nextElementSibling;
    else list.insertBefore(item, cursor);
  }
  if (anchor?.isConnected) listScroll.scrollTop += anchor.getBoundingClientRect().top - anchorTop;
  else listScroll.scrollTop = oldScroll;
}

function syncWriters() {
  const identity = store.writers.join(',');
  if (identity === availableWriters) return;
  availableWriters = identity;
  const previous = writer.value;
  writer.replaceChildren(new Option('All', ''), ...store.writers.map(app => new Option(app, app)));
  writer.value = store.writers.includes(previous) ? previous : '';
}

function announceRead() {
  const banner = byId('read-banner');
  const status = byId('read-status');
  const failure = store.failure || (store.unavailable.length
    ? 'Could not read logs from ' + store.unavailable.join(', ') + '.'
    : '');
  banner.hidden = !failure;
  const message = failure && !store.records.length && !store.ready ? 'Telemetry Unavailable. ' + failure : failure;
  if (status.textContent !== message) status.textContent = message;
  byId('retry').textContent = !store.ready && !store.records.length ? 'Try Again' : 'Retry';
}

function renderList() {
  const query = search.text.trim().toLocaleLowerCase();
  const minimum = levels.indexOf(severity.value);
  const filtered = store.records.filter(line =>
    levels.indexOf(line.level) >= minimum &&
    (!writer.value || line.app === writer.value) &&
    (line.message.toLocaleLowerCase().includes(query) || line.app.toLocaleLowerCase().includes(query)));
  const count = byId('logs-count');
  const total = store.records.length;
  const bounded = store.truncated && total === 300;
  const incomplete = Boolean(store.failure || store.unavailable.length);
  count.hidden = !total && (!store.ready || incomplete);
  count.textContent = bounded ? filtered.length + ' of 300+ Logs'
    : (filtered.length === total ? '' : filtered.length + ' of ') + total + ' Logs';
  syncRows(filtered);
  const state = byId('list-state');
  state.hidden = Boolean(filtered.length || (incomplete && !total && !store.loading));
  if (state.hidden) {
    state.replaceChildren();
  } else if (total) {
    const description = 'Show ' + titleCase(severity.value) + ' and above, written by ' +
      (writer.value || 'all apps') + (query ? ', matching “' + search.text.trim() + '”' : '') + '.';
    state.replaceChildren(element('h2', 'No Matching Logs'), element('p', description));
  } else if (store.ready && !incomplete) {
    state.replaceChildren(element('h2', 'No Logs'), element('p', 'The node returned no records from its apps.'));
  } else if (!state.querySelector('.spinner')) {
    const spinner = element('span', '', 'spinner');
    spinner.setAttribute('aria-hidden', 'true');
    state.replaceChildren(spinner, element('p', 'Reading what was recorded'));
  }
}

function resetCopy() {
  copyGeneration += 1;
  clearTimeout(copyTimer);
  byId('copy-banner').hidden = true;
  byId('copy-status').textContent = '';
  byId('copy-retry').hidden = true;
}

function renderDetail() {
  const line = store.records.find(item => logKey(item) === selection);
  const gone = Boolean(selection && !line);
  const identity = line ?? (gone ? selection : null);
  if (renderedSelection === identity) return;
  renderedSelection = identity;
  resetCopy();
  copy.hidden = !line;
  if (!line) {
    detail.className = 'empty';
    detail.removeAttribute('data-level');
    detail.replaceChildren(
      element('h3', gone ? 'Log unavailable' : 'Select a Log'),
      element('p', gone ? 'This log is no longer available.' : 'Choose a log to read its details.'));
    return;
  }
  detail.className = 'record';
  detail.dataset.level = line.level;
  const facts = element('dl', '');
  for (const [label, value] of [['Written By', line.app], ['Node', line.node], ['Revision', line.revision], ['Log ID', line.id]]) {
    const item = element('div', '');
    item.append(element('dt', label), element('dd', value));
    facts.append(item);
  }
  byId('detail-scroll').scrollTop = 0;
  detail.replaceChildren(
    element('h3', titleCase(line.level), 'level'),
    element('p', line.message, 'record-message'),
    timeFor(line, false),
    facts);
}

function render() {
  if (selection && !store.writers.includes(selection.split(':')[0])) {
    selection = null;
    restoreListScroll = 0;
    workspace.classList.remove('show-detail');
  }
  syncWriters();
  renderList();
  renderDetail();
}

function setSidebar(open) {
  workspace.classList.toggle('show-primary', open);
  byId('sidebar-toggle').setAttribute('aria-expanded', String(open));
  byId('scrim').hidden = !open;
  logsPane.inert = open;
  detailPane.inert = open;
}

function navigate(next) {
  if (view !== next) {
    search.text = '';
    selection = null;
    resetCopy();
    listScroll.scrollTop = 0;
  }
  view = next;
  workspace.classList.remove('show-detail');
  const traces = view === 'traces';
  byId('nav-traces').toggleAttribute('aria-current', traces);
  byId('nav-logs').toggleAttribute('aria-current', !traces);
  byId(traces ? 'nav-traces' : 'nav-logs').setAttribute('aria-current', 'page');
  byId('list-title').textContent = traces ? 'Traces' : 'Logs';
  byId('refresh').hidden = traces;
  byId('logs-content').hidden = traces;
  byId('traces-state').hidden = !traces;
  setSidebar(false);
  render();
  byId('list-title').focus();
}

async function copyRecord() {
  const line = store.records.find(item => logKey(item) === selection);
  if (!line) return;
  resetCopy();
  const generation = copyGeneration;
  let success = true;
  try {
    await navigator.clipboard.writeText(JSON.stringify(line, null, 2));
  } catch {
    success = false;
  }
  if (generation !== copyGeneration) return;
  const banner = byId('copy-banner');
  banner.dataset.success = String(success);
  banner.hidden = false;
  byId('copy-status').textContent = success
    ? '✓ Copied' : 'The clipboard did not take it: this window may not write to it.';
  byId('copy-retry').hidden = success;
  if (success) copyTimer = setTimeout(resetCopy, 3000);
}

function refresh() {
  clearTimeout(pollTimer);
  if (document.hidden) {
    store.pause();
    return;
  }
  void store.refresh();
  pollTimer = setTimeout(refresh, 5000);
}

search.addEventListener('editingChanged', renderList);
severity.addEventListener('change', renderList);
writer.addEventListener('change', renderList);
byId('refresh').addEventListener('click', refresh);
byId('retry').addEventListener('click', refresh);
copy.addEventListener('click', copyRecord);
byId('copy-retry').addEventListener('click', copyRecord);
byId('nav-logs').addEventListener('click', () => navigate('logs'));
byId('nav-traces').addEventListener('click', () => navigate('traces'));
byId('sidebar-toggle').addEventListener('click', () => {
  setSidebar(true);
  byId('sidebar-close').focus();
});
function closeSidebar() {
  setSidebar(false);
  byId('sidebar-toggle').focus();
}
byId('sidebar-close').addEventListener('click', closeSidebar);
byId('scrim').addEventListener('click', closeSidebar);
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && workspace.classList.contains('show-primary')) closeSidebar();
});
wide.addEventListener('change', () => {
  if (wide.matches) setSidebar(false);
});
byId('detail-back').addEventListener('click', () => {
  workspace.classList.remove('show-detail');
  resetCopy();
  listScroll.scrollTop = restoreListScroll;
  (rows.get(selection)?.firstElementChild ?? byId('list-title')).focus({ preventScroll: true });
});
document.addEventListener('visibilitychange', refresh);
window.addEventListener('online', refresh);
window.addEventListener('pagehide', () => {
  clearTimeout(pollTimer);
  store.clear();
  selection = null;
  search.text = '';
  workspace.classList.remove('show-detail');
  render();
});
window.addEventListener('pageshow', event => {
  if (event.persisted) refresh();
});
refresh();
