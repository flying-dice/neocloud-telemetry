"""Serve the archive bytes and model only the supported operator reads."""

from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, unquote, urlsplit

MOUNT = "/apps/telemetry"
INDEX = "/api/apps"
HEALTH = f"{MOUNT}/api/health"
HEALTH_STATE = {"status": "ok", "logs": "operator-api", "traces": "unavailable"}
EPOCH = 1796904900


def record(identifier, seconds, message, level="info"):
    return {
        "id": identifier, "at": EPOCH + seconds, "message": message, "level": level,
        "node": "test-node", "revision": "test-revision",
    }


class Operator:
    def __init__(self):
        self.logs = {
            "reader": [record(1, 60, "Reader warmed"), record(2, 120, "Cache warning", "warn")],
            "writer": [record(1, 180, "Cache failed", "error"), record(2, 30, "Writer quiet", "debug"),
                       record(3, 0, "Writer traced", "trace")],
        }
        self.status = {}
        self.requests = []
        self.rejected = []
        self.held = []
        self.hold = None

    def route(self, route, origin, assets):
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if not request.url.startswith(origin + "/") or request.method != "GET":
            self.rejected.append((request.method, request.url))
            return route.abort()
        if path in {MOUNT, f"{MOUNT}/", *assets} and not url.query:
            return route.continue_()
        if path == "/favicon.ico" and not url.query:
            # Some engines independently request a default site icon.
            return route.fulfill(status=204)
        if path == HEALTH and not url.query:
            return route.fulfill(json=HEALTH_STATE)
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
