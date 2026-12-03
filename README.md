# Telemetry for NeoCloud

This preview reads app logs from the authenticated same-origin operator API. Search or narrow the loaded logs by writer and level, inspect a log and copy its details. The browser keeps at most 300 loaded records and makes read-only requests. The app retains no log copies.

The current control API supplies app logs. A trace-reading API is required for timelines, span detail, probes and jumping from logs to traces. Those features remain outstanding under [NEOC-613](https://flying-dice.atlassian.net/browse/NEOC-613).

- [Requirements](requirements/index.md)
- [Framework7 View](https://framework7.io/docs/view), [Tabs](https://framework7.io/docs/tabs), [List View](https://framework7.io/docs/list-view) and [Form Inputs](https://framework7.io/docs/inputs)
