/* The Telemetry window's state, reads and focus. Pure mapping lives in telemetry.js. */
import { tick } from 'svelte';
import { observeWorkspaceBreakpointFocus } from 'uikit-lit/foundation';
import { OperatorLogs, logKey } from './operator-logs.js';
import { readCapabilities, readTrace, readTraces, runProbe } from './operator-traces.js';
import { matchingLogs, matchingTraces, plural, probeTitle, traceJson } from './telemetry.js';

const compact = matchMedia('(width < 700px)');
const wide = matchMedia('(width >= 900px)');
const pollInterval = 5000;

export const app = $state({
  /** 'logs', 'traces' or 'probes' (Try It); null until the provider's capabilities are read. */
  view: null,
  capabilities: { traces: false, probes: false },
  compact: compact.matches,
  wide: wide.matches,
  navOpen: false,
  showDetail: false,
  // Logs (decision 012)
  records: [], writers: [], unavailable: [], failure: '', truncated: false, ready: false, loading: true,
  query: '', minimum: 'info', writer: '', selection: null,
  // Traces (provider-gated, NEOC-617)
  traces: null, traceTotal: 0, tracesTruncated: false, traceFailure: '', tracesLoading: false,
  traceQuery: '', failedOnly: false, searchOpen: false,
  trace: '', detail: null, detailLoading: false, detailGone: false, detailFailure: '',
  pick: null, linkNotice: '',
  // Try It (provider-gated, story 013, NEOC-613): the chosen probe, the last run, the Render Error alert
  probe: '', probeRun: null, confirmRender: false, broken: false,
  // Copy Details
  copy: null,
});

let pollTimer;
let copyTimer;
let copyGeneration = 0;
let traceRead = 0;
let detailRead = 0;
let restoreListScroll = 0;
const element = id => document.getElementById(id);
const focus = async (id, options) => { await tick(); element(id)?.focus(options); };

/* ---------- Logs ---------- */

const store = new OperatorLogs(sync);

export const currentLog = () => app.records.find(line => logKey(line) === app.selection);
export const logGone = () => Boolean(app.selection && !currentLog());
export const visibleLogs = () => matchingLogs(app.records, app);

/** Copy the reader's state into the window, keeping the reading position anchored on the row at the top. */
function sync() {
  const scroller = element('list-scroll');
  const top = scroller?.getBoundingClientRect().top;
  const anchor = scroller && scroller.scrollTop > 0 && app.view === 'logs'
    ? [...scroller.querySelectorAll('[data-testid=log-row]')].find(row => row.getBoundingClientRect().bottom > top) : undefined;
  const anchorTop = anchor?.getBoundingClientRect().top;
  const before = scroller?.scrollTop;
  Object.assign(app, {
    records: store.records, writers: store.writers, unavailable: store.unavailable, failure: store.failure,
    truncated: store.truncated, ready: store.ready, loading: store.loading,
  });
  if (app.writer && !store.writers.includes(app.writer) && store.ready) app.writer = '';
  // A removed or inaccessible writer takes its open record with it.
  if (app.selection && !store.writers.includes(app.selection.split(':')[0])) {
    app.selection = null;
    restoreListScroll = 0;
    if (app.view === 'logs') app.showDetail = false;
    resetCopy();
  }
  if (anchor || before) {
    void tick().then(() => {
      if (anchor?.isConnected) scroller.scrollTop += anchor.getBoundingClientRect().top - anchorTop;
      else if (scroller) scroller.scrollTop = before;
    });
  }
}

export function chooseLog(line) {
  restoreListScroll = element('list-scroll')?.scrollTop ?? 0;
  app.selection = logKey(line);
  app.linkNotice = '';
  app.showDetail = true;
  resetCopy();
  if (compact.matches) void focus('detail-title');
}

export function setLogFilter(field, value) {
  app[field] = value;
}

/* ---------- Traces ---------- */

const traceFilter = () => ({ query: app.traceQuery, failedOnly: app.failedOnly });
export const visibleTraces = () => matchingTraces(app.traces ?? [], traceFilter());
export const traceFiltering = () => app.failedOnly || Boolean(app.traceQuery.trim());

async function refreshTraces() {
  if (!app.capabilities.traces || app.tracesLoading || document.hidden) return;
  const read = ++traceRead;
  app.tracesLoading = true;
  try {
    const result = await readTraces();
    if (read !== traceRead) return;
    app.traces = result.traces;
    app.traceTotal = result.total;
    app.tracesTruncated = result.truncated;
    app.traceFailure = '';
    const open = app.trace && result.traces.find(item => item.trace === app.trace);
    // A trace the host dropped stays as the window's last copy, with a note (story 014).
    if (app.trace && app.detail && !open) app.detailGone = true;
    else if (open && app.detail && (open.spanCount !== app.detail.spanCount || open.durationMs !== app.detail.durationMs)) {
      void loadDetail(app.trace, true);
    }
  } catch (error) {
    if (read !== traceRead) return;
    if (error.status === 401 || error.status === 403) {
      Object.assign(app, { traces: [], traceTotal: 0, trace: '', detail: null, pick: null });
      app.traceFailure = 'This operator session cannot read the traces.';
    } else {
      app.traceFailure = error.message;
    }
  } finally {
    if (read === traceRead) app.tracesLoading = false;
  }
}

async function loadDetail(id, quiet = false) {
  const read = ++detailRead;
  if (!quiet) Object.assign(app, { detailLoading: true, detailFailure: '' });
  try {
    const detail = await readTrace(id);
    if (read !== detailRead || app.trace !== id) return;
    Object.assign(app, { detail, detailGone: false, detailFailure: '' });
  } catch (error) {
    if (read !== detailRead || app.trace !== id) return;
    if (error.status === 404) app.detailGone = true;
    else if (!quiet) app.detailFailure = error.message;
  } finally {
    if (read === detailRead) app.detailLoading = false;
  }
}

export function chooseTrace(id, pick = null) {
  restoreListScroll = element('list-scroll')?.scrollTop ?? 0;
  const same = app.trace === id;
  Object.assign(app, { trace: id, pick, showDetail: true, linkNotice: '' });
  if (!same) Object.assign(app, { detail: null, detailGone: false });
  resetCopy();
  void loadDetail(id);
  if (compact.matches) void focus('detail-title');
}

/** Choosing a step or log opens its details under it; choosing it again closes them (stories 006 and 007). */
export function toggle(kind, id) {
  app.pick = app.pick?.kind === kind && app.pick.id === id ? null : { kind, id };
}

export function setTraceQuery(text) {
  app.traceQuery = text;
}

export function toggleSearch() {
  app.searchOpen = !app.searchOpen;
  if (app.searchOpen) void tick().then(() => element('trace-search')?.querySelector('input, [role=searchbox]')?.focus?.() ?? element('trace-search')?.focus());
  else app.traceQuery = '';
}

export function toggleFailed() {
  app.failedOnly = !app.failedOnly;
}

/** Show Trace from a log: open its trace with the log's step picked, clearing a search or Failed that would hide it (story 011). */
export async function showTrace(line) {
  if (!app.capabilities.traces || !line.trace) return;
  app.linkNotice = '';
  let detail;
  try {
    detail = await readTrace(line.trace);
  } catch (error) {
    app.linkNotice = error.status === 404
      ? 'This trace is no longer kept. The host keeps traces in memory, so it may have restarted.'
      : 'The node could not return this trace.';
    return;
  }
  if (matchingTraces([detail], traceFilter()).length === 0) Object.assign(app, { traceQuery: '', failedOnly: false, searchOpen: false });
  switchView('traces');
  Object.assign(app, { trace: line.trace, detail, detailGone: false, detailFailure: '', showDetail: true,
    pick: line.span ? { kind: 'span', id: line.span } : null });
  void refreshTraces();
  void focus('detail-title');
}

/* ---------- Try It ---------- */

export function chooseProbe(id) {
  restoreListScroll = element('list-scroll')?.scrollTop ?? 0;
  Object.assign(app, { probe: id, showDetail: true, linkNotice: '' });
  if (compact.matches) void focus('detail-title');
}

/** Run a probe; only one runs at a time. Render Error asks first (decision 009). */
export async function startProbe(kind, confirmed = false) {
  if (!app.capabilities.probes || app.probeRun?.running) return;
  if (kind === 'render' && !confirmed) {
    app.confirmRender = true;
    return;
  }
  app.linkNotice = '';
  app.probeRun = { kind, running: true };
  try {
    const data = await runProbe(kind === 'failing');
    const error = data.error && data.error[0].toUpperCase() + data.error.slice(1);
    app.probeRun = {
      kind, running: false, trace: data.trace, failed: Boolean(error), finished: new Date().toISOString(),
      result: error || (kind === 'render' ? 'Answered, then the page failed to draw' : 'Answered: ' + plural(data.units, 'unit')),
    };
    void refreshTraces();
    // Render Error answers, then makes the page fail to draw on purpose; reloading the window recovers.
    if (kind === 'render') app.broken = true;
  } catch (error) {
    app.probeRun = { kind, running: false, unavailable: error.status === 401 || error.status === 403
      ? 'This operator session cannot run probes.' : probeTitle(kind) + ' could not run. Try again.' };
  }
}

export function answerRenderAlert(run) {
  app.confirmRender = false;
  if (run) void startProbe('render', true);
  else void focus('probe-run');
}

/** Show Trace from the last run: open its trace in Traces (story 013). */
export function showProbeTrace() {
  if (app.probeRun?.trace) void showTrace({ trace: app.probeRun.trace, span: null });
}

/* ---------- Copy Details ---------- */

function resetCopy() {
  copyGeneration += 1;
  clearTimeout(copyTimer);
  app.copy = null;
}

export async function copyDetails() {
  const line = app.view === 'logs' ? currentLog() : null;
  const trace = app.view === 'traces' ? app.detail : null;
  if (!line && !trace) return;
  resetCopy();
  const generation = copyGeneration;
  let ok = true;
  try {
    await navigator.clipboard.writeText(line ? JSON.stringify(line, null, 2) : traceJson(trace));
  } catch {
    ok = false;
  }
  if (generation !== copyGeneration) return;
  app.copy = { ok, fallback: ok && Boolean(trace) && app.detailGone };
  if (ok) copyTimer = setTimeout(resetCopy, 3000);
}

/* ---------- Navigation ---------- */

function switchView(next) {
  if (app.view !== next) {
    Object.assign(app, { query: '', traceQuery: '', searchOpen: false, selection: null, trace: '', detail: null,
      detailGone: false, pick: null, linkNotice: '', probe: '' });
    resetCopy();
    const scroller = element('list-scroll');
    if (scroller) scroller.scrollTop = 0;
  }
  app.view = next;
  app.showDetail = false;
  setNavigation(false, false);
}

export function navigate(next) {
  switchView(next);
  if (next === 'traces') void refreshTraces();
  void focus('list-title');
}

export function setNavigation(open, moveFocus = true) {
  app.navOpen = open && !wide.matches;
  if (moveFocus) void focus(app.navOpen ? 'sidebar-close' : 'sidebar-toggle');
}

export function back() {
  app.showDetail = false;
  app.linkNotice = '';
  resetCopy();
  void tick().then(() => {
    const scroller = element('list-scroll');
    if (scroller) scroller.scrollTop = restoreListScroll;
    const row = app.view === 'logs'
      ? app.selection && element('log-' + app.selection.replace(':', '-'))
      : app.view === 'probes' ? app.probe && element('probe-' + app.probe) : app.trace && element('trace-' + app.trace);
    (row || element('list-title'))?.focus({ preventScroll: true });
  });
}

/* ---------- Reading ---------- */

export function refresh() {
  clearTimeout(pollTimer);
  if (document.hidden) {
    store.pause();
    return;
  }
  void store.refresh();
  void refreshTraces();
  pollTimer = setTimeout(refresh, pollInterval);
}

export function start() {
  const stopObserving = observeWorkspaceBreakpointFocus(element('workspace'), {
    breakpoints: [wide, compact],
    onChange(breakpoint) {
      app.compact = compact.matches;
      app.wide = wide.matches;
      if (breakpoint === wide && wide.matches) setNavigation(false, false);
    },
    fallback(previousFocus) {
      if (previousFocus.matches('[data-testid=detail-back]')) return element('detail-title');
      if (wide.matches) return element('sidebar-title');
      return element(compact.matches && app.showDetail ? 'detail-title' : 'list-title');
    },
  });
  const keydown = event => {
    if (event.key === 'Escape' && app.navOpen) setNavigation(false);
  };
  const visibility = () => refresh();
  const pagehide = () => {
    clearTimeout(pollTimer);
    store.clear();
    Object.assign(app, { selection: null, query: '', showDetail: false, traces: app.capabilities.traces ? [] : null,
      trace: '', detail: null, pick: null });
    resetCopy();
  };
  const pageshow = event => { if (event.persisted) refresh(); };
  document.addEventListener('keydown', keydown);
  document.addEventListener('visibilitychange', visibility);
  window.addEventListener('online', visibility);
  window.addEventListener('pagehide', pagehide);
  window.addEventListener('pageshow', pageshow);
  void readCapabilities().then(capabilities => {
    app.capabilities = capabilities;
    // The qualified build opens Logs (decision 012); a provider with traces opens Traces, as on the card.
    app.view ??= capabilities.traces ? 'traces' : 'logs';
    void refreshTraces();
  });
  refresh();
  return () => {
    stopObserving();
    clearTimeout(pollTimer);
    document.removeEventListener('keydown', keydown);
    document.removeEventListener('visibilitychange', visibility);
    window.removeEventListener('online', visibility);
    window.removeEventListener('pagehide', pagehide);
    window.removeEventListener('pageshow', pageshow);
  };
}
