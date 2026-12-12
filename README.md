# Telemetry for NeoCloud

Read real app logs through the node’s operator API. The default Logs view shows recent records with an Info severity threshold. Change the threshold, choose an app in Written By, or search the app name and message. Open a record to read its UTC timestamp, writer, node, revision and ID or copy the record as JSON.

## Operator access

On a protected node, serve Telemetry through an authenticated same-origin operator gateway. The gateway authorizes the browser session and supplies the node’s operator authorization server-side for GET `/api/apps` and GET `/api/apps/{name}/logs`. The node’s native operator API expects a bearer token, so visiting the app directly on a token-protected node leaves Logs unavailable. Telemetry uses the existing same-origin session and keeps no token in the page. The app needs the existing HTTP and launcher registration permissions.

Telemetry refreshes every five seconds while visible and keeps up to 300 records in page memory. NeoCloud controls how long the source records are retained. A temporary read failure shows a retry while accessible data stays available. When an app is removed or access is lost, Telemetry discards the affected records.

## Traces

The approved Trace route (trace list, timeline, failure card, step and log details, trace search and Show Trace from a log) is built and gated on the provider. Telemetry reads its own `api/health`; only a provider that reports `"traces": "operator-api"` is asked for GET `/api/traces?limit=100` and GET `/api/traces/{id}`, and only its log lines may carry `trace` and `span`. The published health response reports traces unavailable, so on NeoCloud today the Traces view says so ([decision 012](requirements/decisions/012-show-qualified-operator-logs.md)). Bounded trace reads are tracked under [NEOC-617](https://flying-dice.atlassian.net/browse/NEOC-617) and probes under [NEOC-613](https://flying-dice.atlassian.net/browse/NEOC-613). The browser suite proves the route against a capable fixture serving the approved card's traces.

The card's Try It row opens the sample probes ([story 013](requirements/stories/013-generate-sample-traces.md)): Probe, Failing Probe and Render Error, one at a time, each with its last result and Show Trace; Render Error asks first ([decision 009](requirements/decisions/009-ask-before-breaking-the-page.md)). Only a provider whose health also reports `"probes": "operator-api"` is asked to run one, with POST `api/probe` and `{ "fail": false | true }` (the private `_probe` of the [agent telemetry proposal](requirements/designs/001-agent-telemetry.md)); it answers `{ "units": 3, "trace": id }`, or 500 with `{ "error", "trace" }` when the probe fails on purpose. On NeoCloud today Try It says Probes Unavailable. The browser suite proves the probes against the capable fixture.

## Build and package

Telemetry is a Svelte and Vite app on the shared Fleet UI Kit (`uikit-lit`). Use Node.js 22 and the committed lockfile. Run `npm ci --ignore-scripts --no-audit --no-fund` and `npm run build` to build the Kit and write the app, its hashed assets and third-party notices to `app/public` (not committed). `npm run dev` serves the source; set `TELEMETRY_API_ORIGIN` to proxy `/api` to a node or gateway. To build a source archive, run `python3 scripts/package_release.py v0.1.0 dist`. To seal an archive for Linux x64, run `python3 scripts/package_sealed.py v0.1.0 dist --neoc /path/to/neoc` with the Linux neoc v0.4.0-alpha.2 CLI pinned in the [release workflow](.github/workflows/release.yml).

- [Requirements](requirements/index.md)
