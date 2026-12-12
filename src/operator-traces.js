/* Bounded, read-only trace reads (NEOC-617) and sample probes (NEOC-613), offered only by a provider whose health reports them.
   Shapes follow the agent telemetry proposal (requirements/designs/001-agent-telemetry.md). */

export const traceLimit = 100;
const timeout = 10000;
const layers = ['page', 'host', 'backend'];
const statuses = ['ok', 'error', 'unset'];
const severities = ['trace', 'debug', 'info', 'warn', 'error'];
const traceId = /^[0-9a-f]{32}$/;
const spanId = /^[0-9a-f]{8,32}$/;

export class TraceReadError extends Error {
  constructor(status, message = 'The node could not return its traces.') {
    super(message);
    this.status = status;
  }
}

async function request(path, signal, init = {}, accept = response => response.ok) {
  const request = new AbortController();
  const abort = () => request.abort();
  signal?.addEventListener('abort', abort, { once: true });
  if (signal?.aborted) abort();
  const deadline = setTimeout(abort, timeout);
  try {
    const response = await fetch(path, {
      credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: request.signal, ...init,
    });
    if (!accept(response)) throw new TraceReadError(response.status);
    return await response.json();
  } finally {
    clearTimeout(deadline);
    signal?.removeEventListener('abort', abort);
  }
}

const read = (path, signal) => request(path, signal);

const text = value => typeof value === 'string';
const count = value => Number.isSafeInteger(value) && value >= 0;
const time = value => text(value) && Number.isFinite(Date.parse(value));
const attributes = value => value && typeof value === 'object' && !Array.isArray(value) && Object.values(value).every(text);

function summary(item) {
  return item && traceId.test(item.trace) && text(item.call) && text(item.app) && time(item.started) &&
    count(item.durationMs) && count(item.spanCount) && count(item.failed);
}

function span(item) {
  return item && spanId.test(item.id) && (item.parent === null || spanId.test(item.parent)) && text(item.name) &&
    layers.includes(item.layer) && text(item.app) && count(item.startMs) && count(item.durationMs) &&
    statuses.includes(item.status) && attributes(item.attributes);
}

function log(item) {
  return item && time(item.time) && severities.includes(item.severity) && text(item.message) && layers.includes(item.layer) &&
    text(item.app) && (item.span === null || spanId.test(item.span)) && (item.attributes === undefined || attributes(item.attributes));
}

/** Read the newest traces: `{ traces, total, truncated }`, newest first. */
export async function readTraces(signal) {
  const data = await read('/api/traces?limit=' + traceLimit, signal);
  if (!data || !Array.isArray(data.traces) || data.traces.length > traceLimit || !data.traces.every(summary) ||
      !count(data.total) || typeof data.truncated !== 'boolean') {
    throw new TraceReadError(502);
  }
  return data;
}

/** Read one trace with its spans and its logs; a 404 means the host no longer keeps it. */
export async function readTrace(id, signal) {
  const data = await read('/api/traces/' + encodeURIComponent(id), signal);
  if (!summary(data) || data.trace !== id || !Array.isArray(data.spans) || !data.spans.every(span) ||
      !Array.isArray(data.logs) || !data.logs.every(log)) {
    throw new TraceReadError(502);
  }
  return data;
}

/** The provider's capabilities, from the app's own health route. Anything unreadable offers logs only. Probes record
    traces, so a provider offers them only with trace reads (story 013, NEOC-613). */
export async function readCapabilities() {
  try {
    const health = await read(new URL('api/health', document.baseURI).pathname);
    const traces = health?.traces === 'operator-api';
    return { traces, probes: traces && health?.probes === 'operator-api' };
  } catch {
    return { traces: false, probes: false };
  }
}

/** Run a sample probe through the app's own private `_probe` operation (requirements/designs/001-agent-telemetry.md):
    POST `api/probe` with `{ fail }`. It answers `{ units, trace }`; a failing probe answers 500 with `{ error, trace }`,
    the error it raised on purpose. Either way the call is recorded as the trace named. */
export async function runProbe(fail, signal) {
  const data = await request(new URL('api/probe', document.baseURI).pathname, signal, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ fail }),
  }, response => response.ok || response.status === 500);
  if (!data || !traceId.test(data.trace) || (fail ? !text(data.error) : !count(data.units))) {
    throw new TraceReadError(502, 'The probe did not run.');
  }
  return data;
}
