import assert from 'node:assert/strict';
import { test } from 'node:test';
import { OperatorLogs } from '../app/public/operator-logs.js';

globalThis.document = { hidden: false };
const reader = '/apps/telemetry/log-reader';

test('VOS reads the index and log page from the scoped reader without a bearer', async () => {
  const calls = [];
  globalThis.fetch = async (path, options) => {
    calls.push(path);
    assert.equal(options.headers, undefined);
    return Response.json(path.endsWith('/writers') ? { apps: { notes: 'live' } } : { lines: [] });
  };
  const store = new OperatorLogs(() => {});
  await store.refresh();
  assert.deepEqual(calls, [`${reader}/writers`, `${reader}/logs/notes?after=0&limit=301`]);
  assert.equal(store.ready, true);
});

test('a missing reader selects standalone access for this refresh', async () => {
  const calls = [];
  globalThis.fetch = async path => {
    calls.push(path);
    if (path.startsWith(reader)) return new Response(null, { status: 404 });
    return Response.json(path === '/api/apps' ? { apps: { notes: 'live' } } : { lines: [] });
  };
  const store = new OperatorLogs(() => {});
  await store.refresh();
  assert.deepEqual(calls, [`${reader}/writers`, '/api/apps', '/api/apps/notes/logs?after=0&limit=301']);
  assert.equal(store.ready, true);
});

test('reader failure does not send requests to the operator API', async () => {
  const calls = [];
  globalThis.fetch = async path => {
    calls.push(path);
    return new Response(null, { status: 502 });
  };
  const store = new OperatorLogs(() => {});
  await store.refresh();
  assert.deepEqual(calls, [`${reader}/writers`]);
  assert.equal(store.ready, false);
  assert.ok(store.failure);
});
