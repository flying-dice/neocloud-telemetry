"""Serve the archive bytes and model only the supported operator reads.

`Operator(traces=True)` models a provider with bounded trace reads (NEOC-617) and sample probes (NEOC-613), and serves the
approved card's traces (neocloud-apps/design/2026-12-03-migration-review/15-telemetry.png); `probes=False` drops the probes.
The default models the qualified node (decision 012), which offers neither."""

import json
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, unquote, urlsplit

MOUNT = "/apps/telemetry"
INDEX = "/api/apps"
HEALTH = f"{MOUNT}/api/health"
HEALTH_STATE = {"status": "ok", "logs": "operator-api", "traces": "unavailable"}
CAPABLE_HEALTH = {**HEALTH_STATE, "traces": "operator-api"}
PROBE_HEALTH = {**CAPABLE_HEALTH, "probes": "operator-api"}
TRACES = "/api/traces"
PROBE = f"{MOUNT}/api/probe"
EPOCH = 1796904900


def record(identifier, seconds, message, level="info", **links):
    return {
        "id": identifier, "at": EPOCH + seconds, "message": message, "level": level,
        "node": "test-node", "revision": "test-revision", **links,
    }


def span(identifier, parent, name, layer, start, duration, status="ok", **attributes):
    return {"id": identifier, "parent": parent, "name": name, "layer": layer, "app": "", "startMs": start,
            "durationMs": duration, "status": status, "attributes": attributes}


def trace(identifier, call, app, started, spans, logs=()):
    spans = [{**item, "app": app} for item in spans]
    return {
        "trace": identifier, "call": call, "app": app, "started": started,
        "durationMs": max(item["startMs"] + item["durationMs"] for item in spans), "spanCount": len(spans),
        "failed": sum(item["status"] == "error" for item in spans), "spans": spans,
        "logs": [{"app": app, "trace": identifier, "attributes": {}, **item} for item in logs],
    }


SEARCH = "23bb709f80fa4db6b5c9f88b0aec5fa1"
QUERY_INDEX = "4e1f0c2a9b7d6e05"


def card_traces():
    """The four traces on the approved Telemetry card, newest first."""
    return [
        trace(SEARCH, "notes.search", "Notes", "2026-12-03T09:41:08.215Z", [
            span("9a0c51e2d4b37f10", None, "Search requested", "page", 0, 284, query="budget"),
            span("c3d2b1a0f9e8d7c6", "9a0c51e2d4b37f10", "app.call", "host", 7, 267, method="notes.search"),
            span("7f6e5d4c3b2a1908", "c3d2b1a0f9e8d7c6", "notes.search", "backend", 24, 239),
            span(QUERY_INDEX, "7f6e5d4c3b2a1908", "query_index", "backend", 48, 204, "error", error="timed out", index="notes"),
        ], [{"time": "2026-12-03T09:41:08.467Z", "severity": "error", "message": "Search index did not respond in time.",
             "layer": "backend", "span": QUERY_INDEX, "attributes": {"timeout_ms": "200"}}]),
        trace("0b9a8c7d6e5f40312a1b0c9d8e7f6a5b", "todos.list", "Todos", "2026-12-03T09:41:07.102Z", [
            span("1a2b3c4d5e6f7081", None, "List requested", "page", 0, 37),
            span("2b3c4d5e6f708192", "1a2b3c4d5e6f7081", "app.call", "host", 3, 32, method="todos.list"),
            span("3c4d5e6f708192a3", "2b3c4d5e6f708192", "todos.list", "backend", 6, 25),
        ], [{"time": "2026-12-03T09:41:07.130Z", "severity": "info", "message": "Listed 12 todos.", "layer": "backend",
             "span": "3c4d5e6f708192a3"}]),
        trace("5d4c3b2a19087f6e5d4c3b2a19087f6e", "notes.list", "Notes", "2026-12-03T09:41:05.640Z", [
            span("4d5e6f708192a3b4", None, "Notes opened", "page", 0, 52),
            span("5e6f708192a3b4c5", "4d5e6f708192a3b4", "app.call", "host", 4, 46, method="notes.list"),
            span("6f708192a3b4c5d6", "5e6f708192a3b4c5", "notes.list", "backend", 9, 38),
        ]),
        trace("9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b", "calculator.evaluate", "Calculator", "2026-12-03T09:41:02.031Z", [
            span("708192a3b4c5d6e7", None, "Evaluate", "page", 0, 8),
            span("8192a3b4c5d6e7f8", "708192a3b4c5d6e7", "calculator.evaluate", "host", 1, 6, method="calculator.evaluate"),
        ]),
    ]


def probe_trace(number, fail):
    """The trace a probe records: the page's call, the host's app call and the backend handler (the prototype's _probe)."""
    page, host, backend = (f"{number:04x}{layer:012x}" for layer in (1, 2, 3))
    status = "error" if fail else "ok"
    error = {"error": "the probe failed on purpose"} if fail else {}
    return trace(f"{0xfeed0000 + number:032x}", "_probe", "Telemetry", f"2026-12-03T09:41:{10 + number:02d}.000Z", [
        span(page, None, "rpc _probe", "page", 0, 130, status, **{"rpc.method": "_probe"}, **error),
        span(host, page, "app.call _probe", "host", 5, 124, app="telemetry"),
        span(backend, host, "handler _probe", "backend", 12, 118, status, **({"fail": "true", **error} if fail else {"units": "3"})),
    ], [{"time": f"2026-12-03T09:41:{10 + number:02d}.050Z", "severity": "error" if fail else "info",
         "message": "The probe failed on purpose" if fail else "Probe ran", "layer": "backend", "span": backend}])


class Operator:
    def __init__(self, traces=False, probes=None):
        self.capable = traces
        self.probes = traces if probes is None else probes and traces
        self.traces = card_traces() if traces else []
        self.trace_requests = []
        self.probe_requests = []
        self.hold_probe = False
        self.held_probes = []
        self.logs = {
            "reader": [record(1, 60, "Reader warmed"), record(2, 120, "Cache warning", "warn")],
            "writer": [record(1, 180, "Cache failed", "error"), record(2, 30, "Writer quiet", "debug"),
                       record(3, 0, "Writer traced", "trace")],
        }
        if traces:
            self.logs["notes"] = [
                record(1, 200, "Search index did not respond in time.", "error", trace=SEARCH, span=QUERY_INDEX),
                record(2, 210, "Notes opened outside a call", trace=None, span=None),
            ]
        self.status = {}
        self.requests = []
        self.rejected = []
        self.held = []
        self.hold = None

    def route(self, route, origin, assets):
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if self.probes and request.url.startswith(origin + "/") and request.method == "POST" and path == PROBE and not url.query:
            body = json.loads(request.post_data or "null")
            self.probe_requests.append(body)
            if self.hold_probe:
                self.held_probes.append((route, body))
                return None
            return self.answer_probe(route, body)
        if not request.url.startswith(origin + "/") or request.method != "GET":
            self.rejected.append((request.method, request.url))
            return route.abort()
        if path in {MOUNT, f"{MOUNT}/", *assets} and not url.query:
            return route.continue_()
        if path == "/favicon.ico" and not url.query:
            # Some engines independently request a default site icon.
            return route.fulfill(status=204)
        if path == HEALTH and not url.query:
            return route.fulfill(json=PROBE_HEALTH if self.probes else CAPABLE_HEALTH if self.capable else HEALTH_STATE)
        if self.capable and path == TRACES and url.query == "limit=100":
            self.trace_requests.append(None)
            status = self.status.get(TRACES, 200)
            summaries = [{key: value for key, value in item.items() if key not in ("spans", "logs")} for item in self.traces]
            return route.fulfill(status=status, json={"traces": summaries[:100], "total": len(summaries),
                                                      "truncated": len(summaries) > 100} if status == 200 else {"error": "Unavailable"})
        if self.capable and path.startswith(TRACES + "/") and not url.query:
            identifier = unquote(path[len(TRACES) + 1:])
            self.trace_requests.append(identifier)
            found = next((item for item in self.traces if item["trace"] == identifier), None)
            return route.fulfill(status=200, json=found) if found else route.fulfill(status=404, json={
                "error": f"There is no trace {identifier}. The host keeps traces in memory only, so it may have restarted."})
        if path == INDEX and not url.query:
            self.requests.append((path, None))
            status = self.status.get(path, 200)
            return route.fulfill(status=status, json={"apps": {
                writer: "test-revision" for writer in self.logs
            }} if status == 200 else {"error": "Unavailable"})

        prefix = f"{INDEX}/"
        if path.startswith(prefix) and path.endswith("/logs"):
            writer = unquote(path[len(prefix):-len("/logs")])
            query = parse_qs(url.query)
            if writer in self.logs and set(query) == {"after", "limit"}:
                after, limit = (query[key][0] for key in ("after", "limit"))
                if after.isdigit() and limit.isdigit() and 1 <= int(limit) <= 301:
                    self.requests.append((writer, int(after)))
                    if writer == self.hold:
                        self.held.append((route, writer, int(after), int(limit)))
                        request.frame.evaluate('window.testWriterRequestHeld = true')
                        return
                    return self.reply(route, writer, int(after), int(limit))
        self.rejected.append((request.method, request.url))
        route.abort()

    def reply(self, route, writer, after, limit):
        status = self.status.get(writer, 200)
        lines = sorted(
            (line for line in self.logs[writer] if line["id"] > after),
            key=lambda line: line["id"],
        )[-limit:]
        route.fulfill(status=status, json={"lines": lines} if status == 200 else {"error": "Unavailable"})

    def answer_probe(self, route, body):
        """A probe answers 3 units, or raises on purpose when asked to fail; either way its call is recorded as a trace."""
        if not isinstance(body, dict) or set(body) != {"fail"} or not isinstance(body["fail"], bool):
            return route.fulfill(status=400, json={"error": "Expected { fail }"})
        recorded = probe_trace(len(self.probe_requests), body["fail"])
        self.traces.insert(0, recorded)
        if body["fail"]:
            return route.fulfill(status=500, json={"error": "the probe failed on purpose", "trace": recorded["trace"]})
        return route.fulfill(json={"units": 3, "trace": recorded["trace"]})

    def release_probes(self):
        self.hold_probe = False
        held, self.held_probes = self.held_probes, []
        for route, body in held:
            self.answer_probe(route, body)

    def release(self):
        self.hold = None
        held, self.held = self.held, []
        for request in held:
            self.reply(*request)


@contextmanager
def serve(public_dir):
    class Static(SimpleHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            if path in (MOUNT, f"{MOUNT}/"):
                self.path = "/index.html"
            elif path.startswith(f"{MOUNT}/"):
                self.path = path.removeprefix(MOUNT)
            else:
                self.send_response(404)
                self.end_headers()
                return
            try:
                super().do_GET()
            except ConnectionError:
                pass

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Static, directory=public_dir)) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()
