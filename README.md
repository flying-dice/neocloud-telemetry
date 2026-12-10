# Telemetry for NeoCloud

Read real app logs through the node’s operator API. The default Logs view shows recent records with an Info severity threshold. Change the threshold, choose an app in Written By, or search the app name and message. Open a record to read its UTC timestamp, writer, node, revision and ID or copy the record as JSON.

## Operator access

On a protected node, serve Telemetry through an authenticated same-origin operator gateway. The gateway authorizes the browser session and supplies the node’s operator authorization server-side for GET `/api/apps` and GET `/api/apps/{name}/logs`. The node’s native operator API expects a bearer token, so visiting the app directly on a token-protected node leaves Logs unavailable. Telemetry uses the existing same-origin session and keeps no token in the page. The app needs the existing HTTP and launcher registration permissions.

Telemetry refreshes every five seconds while visible and keeps up to 300 records in page memory. NeoCloud controls how long the source records are retained. A temporary read failure shows a retry while accessible data stays available. When an app is removed or access is lost, Telemetry discards the affected records. The Traces view reports that traces are unavailable. Timeline and probe functionality are tracked under [NEOC-613](https://flying-dice.atlassian.net/browse/NEOC-613).

## Build and package

Use Node.js 22 and the committed lockfile. Run `npm ci --ignore-scripts --no-audit --no-fund` and `npm run build` to regenerate the self-contained UIKit module and third-party notices. To build a source archive, run `python3 scripts/package_release.py v0.1.0 dist`. To seal an archive for Linux x64, run `python3 scripts/package_sealed.py v0.1.0 dist --neoc /path/to/neoc` with the Linux neoc v0.4.0-alpha.2 CLI pinned in the [release workflow](.github/workflows/release.yml).

- [Requirements](requirements/index.md)
