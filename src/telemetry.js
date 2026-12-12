/* Pure mapping for the Telemetry window: words, times, the timeline and Copy Details. */
import { levels } from './operator-logs.js';

export const titleCase = value => value[0].toUpperCase() + value.slice(1);
export const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

/** A log line's Unix-second time as ISO 8601 UTC. */
export const logTime = line => new Date(line.at * 1000).toISOString();
/** "2026-12-10 12:18:00.000 UTC", the time a log detail reads. */
export const longTime = iso => iso.replace('T', ' ').replace('Z', ' UTC');
/** "12:18:00.000", or "12:18:00" without milliseconds (UTC). */
export const clock = (iso, ms = true) => iso.slice(11, ms ? 23 : 19);

/** "284 ms", or "1.25 s" from a second. */
export const duration = ms => (ms < 1000 ? Math.round(ms) + ' ms' : (ms / 1000).toFixed(2).replace(/\.?0+$/, '') + ' s');

export const layerTitle = layer => titleCase(layer);
/** A layer's tone and SF Symbol name: named, drawn with a glyph and a colour (decision 006). As on the card: Page in the
    accent, Host mint, Backend violet. */
export const layerSymbol = { page: 'macwindow', host: 'arrow.triangle.branch', backend: 'tray' };
export const layerTone = { page: 'tint', host: 'mint', backend: 'violet' };
export const severitySymbol = { trace: 'ant', debug: 'ant', info: 'info.circle', warn: 'exclamationmark.triangle', error: 'exclamationmark.circle' };
export const severityTone = { trace: 'gray', debug: 'gray', info: 'tint', warn: 'orange', error: 'red' };

/** Logs at or above a minimum level, by one writer or all, matching a search of message or writer. */
export function matchingLogs(records, { minimum, writer, query }) {
  const floor = levels.indexOf(minimum);
  const needle = query.trim().toLocaleLowerCase();
  return records.filter(line => levels.indexOf(line.level) >= floor && (!writer || line.app === writer) &&
    (line.message.toLocaleLowerCase().includes(needle) || line.app.toLocaleLowerCase().includes(needle)));
}

/** Traces whose call or app contains the search, and only failed ones when Failed is on (stories 002 and 003). */
export function matchingTraces(traces, { query, failedOnly }) {
  const needle = query.trim().toLocaleLowerCase();
  return traces.filter(trace => (!failedOnly || trace.failed > 0) &&
    (!needle || trace.call.toLocaleLowerCase().includes(needle) || trace.app.toLocaleLowerCase().includes(needle)));
}

/** "4 Traces", or "1 of 4 Traces" while a search or Failed is on. */
export function tracesCount(shown, total, filtering) {
  return filtering ? shown + ' of ' + plural(total, 'Trace') : plural(total, 'Trace');
}

/** Spans in timeline order: parents before children, siblings by start; an orphan is a root (story 004). */
export function timeline(trace) {
  const ids = new Set(trace.spans.map(span => span.id));
  const children = new Map();
  for (const span of trace.spans) {
    const parent = span.parent && ids.has(span.parent) && span.parent !== span.id ? span.parent : null;
    if (!children.has(parent)) children.set(parent, []);
    children.get(parent).push(span);
  }
  const ordered = [];
  const seen = new Set();
  const walk = (parent, depth) => {
    for (const span of (children.get(parent) ?? []).sort((a, b) => a.startMs - b.startMs || a.name.localeCompare(b.name))) {
      if (seen.has(span.id)) continue;
      seen.add(span.id);
      ordered.push({ span, depth });
      walk(span.id, depth + 1);
    }
  };
  walk(null, 0);
  return ordered;
}

/** Where a bar starts and how wide it is, as fractions of the trace's own duration (decision 005), at least 4 pt wide. */
export function bar(span, trace) {
  const total = Math.max(trace.durationMs, 1);
  const start = Math.min(Math.max(span.startMs / total, 0), 1);
  const width = Math.min(Math.max(span.durationMs / total, 0), 1 - start);
  return { start, width };
}

/** The failure in words (decision 004): the count, then the deepest failed step and its error. */
export function fault(trace) {
  const failed = timeline(trace).filter(({ span }) => span.status === 'error');
  if (!failed.length) return null;
  const deepest = failed.reduce((best, entry) => (entry.depth >= best.depth ? entry : best));
  const error = deepest.span.attributes.error?.trim();
  const detail = deepest.span.name + ' ' + (error || 'failed');
  return {
    title: failed.length === 1 ? 'Something in this trace failed.' : failed.length + ' things in this trace failed.',
    detail: /[.!?]$/.test(detail) ? detail : detail + '.',
  };
}

/** One JSON document for a trace: every span in timeline order with depth, timing and attributes, then its logs (decision 008). */
export function traceJson(trace) {
  const { spans, logs, ...summary } = trace;
  return JSON.stringify({
    ...summary,
    spans: timeline(trace).map(({ span, depth }) => ({ ...span, depth })),
    logs: logs.slice().sort((a, b) => Date.parse(a.time) - Date.parse(b.time)),
  }, null, 2);
}

/** The sample probes under Try It (story 013), in the prototype's words. */
export const probes = [
  { id: 'ok', title: 'Probe', symbol: 'waveform.path',
    explain: 'Calls a sample operation that answers. The call is recorded like any other.',
    footer: 'Its trace appears under Traces within a few seconds.' },
  { id: 'failing', title: 'Failing Probe', symbol: 'exclamationmark.triangle',
    explain: 'Calls a sample operation whose backend raises an error on purpose, so you can see a failed trace.',
    footer: 'Its trace appears under Traces within a few seconds.' },
  { id: 'render', title: 'Render Error', symbol: 'rectangle.badge.xmark',
    explain: 'Calls a sample operation that answers, then makes this window’s page fail to draw on purpose, so you can see a page error recorded.',
    footer: 'This breaks the page on purpose. Reload the window to recover.' },
];
export const probeTitle = id => probes.find(probe => probe.id === id)?.title ?? 'Probe';
