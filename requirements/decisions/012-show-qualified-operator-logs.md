---
type: decision
decided_on: 2026-12-10
---

# Show qualified operator logs on NeoCloud

The Fleet build opens Logs and offers an explicit Traces Unavailable view. On the private VOS deployment it loads the approved app index and logs using the same-origin Fleet log reader. The browser needs no access code. A standalone deployment with no reader continues to use the same-origin operator API. The app health response remains `{ "status": "ok", "logs": "operator-api", "traces": "unavailable" }`. Trace, span, sample probe and agent stories await a qualified provider. Log fields and copy follow the node record, so Written By means the app that produced the line. The client adds the writer from the endpoint and formats its Unix-second timestamp as UTC with milliseconds.

- The log reader's writer index and per-writer logs load without a browser credential. A 404 from the log reader's writer index selects the standalone operator API. Other failures stay on the reader and show recovery controls.

## Fleet acceptance criteria

- Open at 900 CSS pixels or wider for sidebar, list and detail. At 700–899 the sidebar opens over the list and detail. Below 700 the sidebar, Logs and Log detail form a navigable stack. The light and dark surfaces follow the approved split-view design. Controls have accessible names, keyboard focus, and 44-pixel targets.
- On slow or slashless launch, the app loads its own bundled assets and shows a loading state before the operator reads finish. It shows a retryable failure when a read fails, and distinguishes no records from no filter matches.
- The log list orders real records by time newest first. It retains up to 300 unique writer and record ID pairs and indicates when the limit hides records. Severity uses a minimum threshold starting at Info. Writer selects a real app and combines with severity and case-insensitive search over writer and message.
- Select a log to see its message, severity, writer, node, revision, ID and UTC time. Copy Details writes the same record as JSON and announces success or clipboard refusal. Going back to Logs preserves the search, filters and reading position. Switching to Traces clears the search and preserves the two filters.
- Logs refresh every five seconds while visible, including on return to the page. The first fetch uses `after=0`; subsequent successful reads advance each writer's exclusive ID cursor. Updates retain active details and preserve scroll position. A selected record leaving the 300-record window gives an unavailable detail message.
- Temporary per-writer failures keep the last authorized records, identify the affected writer, and leave successful writers usable. Restored connectivity or Retry resumes reads. Older responses cannot restore stale state. Loss of operator access clears sensitive records, open detail and copy feedback. Removed or inaccessible writers lose their cached data and any selection from them. Records and credentials stay out of browser persistence.
- The release pipeline verifies the vendored UI build, then creates a sealed NeoCloud archive and a source archive using the pinned published CLI. The app uses its existing grants.

## Rationale

The qualified node returns app logs and their stable IDs through the operator API. The Fleet presentation adopts the approved screen hierarchy while limiting displayed data and actions to the qualified capability. NeoCloud determines log retention. The page keeps a temporary reading window in memory.

## Verification

All 19 browser scenarios passed in Chromium and WebKit on the sealed Linux x64 build from `0e9cce06b6a9a79ba3f3026f34b36e1ee988fe5c` (SHA-256 `67265aafc512fdae8cd3aa253ebb8b7fe98e8b71c3308d8568523edb342a0da6`). Independent Windows Chrome and WebKit review exercised the deployed app through a same-origin operator gateway on a scratch NeoCloud node, including the locked state on direct access to the protected node. The live contract check confirmed the exact health payload, real operator records and six served assets identical to the archive. All six package tests passed in WSL, and both archives reproduced byte-for-byte from the Git export. The responsive checks used browser viewports for iPhone and iPad sizes.

The first hosted macOS WebKit run measured the native filter pickers at 21 CSS pixels. The corrected build uses an explicit 44-pixel control box and a visible chevron while keeping native dropdown selection. Independent Windows Chrome and WebKit verification confirmed the accessible dropdown names, 44-pixel heights and tap targets at the edges. Verification on the hosted macOS runner is tracked in GitHub Actions. [First macOS WebKit run](https://github.com/flying-dice/neocloud-telemetry/actions/runs/48639850577/job/149486308172)

## Related

- [Telemetry window](../designs/002-telemetry-window.md)
- [Browse logs](../stories/008-browse-logs.md)
- [Filter logs by level and writer](../stories/009-filter-logs-by-level-and-writer.md)
- [Find a log](../stories/010-find-a-log.md)
- [Copy details for a report](../stories/012-copy-details-for-a-report.md)
- [Stay current while reading](../stories/014-stay-current-while-reading.md)
- [Recover when telemetry cannot be read](../stories/015-recover-when-telemetry-cannot-be-read.md)
