const capacity = 300;
const readLimit = capacity + 1;
const timeout = 10000;
const writerConcurrency = 6;

export const levels = ['trace', 'debug', 'info', 'warn', 'error'];

const traceId = /^[0-9a-f]{32}$/;
const spanId = /^[0-9a-f]{8,32}$/;
const optionalLink = (value, pattern) => value === undefined || value === null || (typeof value === 'string' && pattern.test(value));

class ReadError extends Error {
  constructor(status) {
    super('The node could not return its logs.');
    this.status = status;
  }
}

async function read(path, signal) {
  const request = new AbortController();
  const abort = () => request.abort();
  signal.addEventListener('abort', abort, { once: true });
  if (signal.aborted) abort();
  const deadline = setTimeout(abort, timeout);
  try {
    const response = await fetch(path, {
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      signal: request.signal,
    });
    if (!response.ok) throw new ReadError(response.status);
    return await response.json();
  } finally {
    clearTimeout(deadline);
    signal.removeEventListener('abort', abort);
  }
}

async function readWriters(signal) {
  const { apps } = await read('/api/apps', signal);
  if (!apps || Array.isArray(apps) || typeof apps !== 'object' ||
      Object.entries(apps).some(([app, revision]) => !/^[a-z0-9][a-z0-9-]*$/.test(app) || typeof revision !== 'string')) {
    throw new ReadError(502);
  }
  return Object.keys(apps).sort();
}

async function readLogs(app, cursor, signal) {
  const path = '/api/apps/' + encodeURIComponent(app) + '/logs?after=' + cursor + '&limit=' + readLimit;
  const { lines } = await read(path, signal);
  if (!Array.isArray(lines) || lines.length > readLimit ||
      lines.some(line => !line || !Number.isSafeInteger(line.id) || line.id < 1 ||
        !Number.isFinite(line.at) || Math.abs(line.at) > 8.64e12 ||
        !levels.includes(line.level) ||
        [line.message, line.revision, line.node].some(value => typeof value !== 'string') ||
        // A provider with bounded trace reads (NEOC-617) names the trace and step a line was written in.
        !optionalLink(line.trace, traceId) || !optionalLink(line.span, spanId))) {
    throw new ReadError(502);
  }
  return lines.filter(line => line.id > cursor).map(({ id, at, level, message, revision, node, trace, span }) => ({
    app, id, at, level, message, revision, node, ...(trace !== undefined && { trace, span: span ?? null }),
  }));
}

export const logKey = line => line.app + ':' + line.id;
const newestFirst = (left, right) => right.at - left.at || right.id - left.id || left.app.localeCompare(right.app);

export class OperatorLogs {
  records = [];
  writers = [];
  unavailable = [];
  failure = '';
  truncated = false;
  ready = false;
  onChange;
  #cursors = new Map();
  #active;

  constructor(onChange) {
    this.onChange = onChange;
  }

  get loading() {
    return Boolean(this.#active);
  }

  #forget(app) {
    this.#cursors.delete(app);
    this.records = this.records.filter(line => line.app !== app);
  }

  pause() {
    this.#active?.abort();
    this.#active = undefined;
  }

  clear() {
    this.pause();
    this.#cursors.clear();
    this.records = [];
    this.writers = [];
    this.unavailable = [];
    this.failure = '';
    this.truncated = false;
    this.ready = false;
  }

  async refresh() {
    if (this.#active || document.hidden) return;
    const controller = new AbortController();
    const { signal } = controller;
    const current = () => this.#active === controller && !signal.aborted;
    this.#active = controller;
    this.onChange();
    const failures = [];
    let successes = 0;
    try {
      const apps = await readWriters(signal);
      if (!current()) return;
      this.failure = '';
      for (const app of this.writers) {
        if (!apps.includes(app)) this.#forget(app);
      }
      this.writers = apps;
      this.unavailable = this.unavailable.filter(app => apps.includes(app));
      this.onChange();
      for (let offset = 0; current() && offset < apps.length; offset += writerConcurrency) {
        await Promise.all(apps.slice(offset, offset + writerConcurrency).map(async app => {
          try {
            const lines = await readLogs(app, this.#cursors.get(app) ?? 0, signal);
            if (!current()) return;
            if (lines.length) {
              this.#cursors.set(app, Math.max(...lines.map(line => line.id)));
              const merged = new Map([...this.records, ...lines].map(line => [logKey(line), line]));
              this.truncated ||= merged.size > capacity;
              this.records = [...merged.values()].sort(newestFirst).slice(0, capacity);
            }
            successes += 1;
          } catch (error) {
            if (!current()) return;
            if (error.status === 401) {
              this.#accessLost();
            } else {
              if (error.status === 403 || error.status === 404) {
                this.#forget(app);
                this.writers = this.writers.filter(name => name !== app);
              }
              failures.push(app);
              this.unavailable = failures.slice().sort();
              this.onChange();
            }
          }
        }));
      }
      if (!current()) return;
      this.unavailable = failures.sort();
      this.ready ||= successes > 0 || apps.length === 0;
    } catch (error) {
      if (!current()) return;
      if (error.status === 401 || error.status === 403) {
        this.#accessLost();
      } else {
        this.failure = 'The node could not return its logs.';
      }
    } finally {
      if (current()) {
        this.#active = undefined;
        this.onChange();
      }
    }
  }

  #accessLost() {
    this.clear();
    this.failure = 'This operator session cannot read the logs.';
    this.onChange();
  }
}
