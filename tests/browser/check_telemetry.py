"""Check the sealed Telemetry UI against controlled read-only node responses."""

import argparse
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from fixture import INDEX, MOUNT, PROBE, QUERY_INDEX, SEARCH, TRACES, Operator, record, serve

VIEWPORTS = ((1100, 700), (1032, 1376), (834, 1194), (852, 393), (393, 852), (360, 420))
WIDE = {"width": 1100, "height": 700}
ROWS = "log-row"


def item(page, identifier):
    control = page.get_by_test_id(identifier)
    return control.get_by_role("searchbox") if identifier == "log-search" else control


def row(page, writer, identifier):
    return item(page, ROWS).and_(page.locator(f'[data-writer="{writer}"][data-log-id="{identifier}"]'))


def detail(page):
    return item(page, "log-detail")


def wait_for_held(page, host):
    # The page's Content Security Policy refuses string evaluation, so wait on the fixture rather than the page.
    for _ in range(100):
        if host.held:
            return
        page.wait_for_timeout(50)
    raise AssertionError(f"no writer request was held: {host.requests}")


def settle_round(page, action):
    with page.expect_response(lambda response: response.url.split("?")[0].endswith("/writer/logs")):
        action()


def permission_notice(page):
    expect(item(page, "read-status")).to_contain_text(
        re.compile(r"(access|authoriz|session|permission|sign in|read logs)", re.I)
    )


def browse(page, host):
    expect(item(page, ROWS)).to_have_count(3)
    expect(item(page, ROWS)).to_have_text([
        re.compile("Cache failed"), re.compile("Cache warning"), re.compile("Reader warmed"),
    ])
    latest = row(page, "writer", 1)
    for text in ("Cache failed", "writer", "error"):
        expect(latest).to_contain_text(text, ignore_case=True)
    latest.tap()
    for text in ("Cache failed", "writer", "error", "test-node", "test-revision"):
        expect(detail(page)).to_contain_text(text, ignore_case=True)
    expect(detail(page)).to_contain_text("2026-12-10 12:18:00.000 UTC")
    row(page, "reader", 1).tap()
    expect(detail(page)).to_contain_text("Reader warmed")
    expect(detail(page)).not_to_contain_text("Cache failed")

    item(page, "nav-traces").tap()
    expect(page.get_by_text(re.compile(r"traces (are )?unavailable", re.I)).first).to_be_visible()
    # Try It is on the card, but the qualified node runs no probes (decision 012): it says so and offers no Run.
    item(page, "nav-probes").tap()
    expect(item(page, "nav-probes")).to_have_attribute("aria-current", "true")
    expect(page.locator("#list-title")).to_have_text("Try It")
    expect(item(page, "probes-unavailable")).to_be_visible()
    expect(page.get_by_text(re.compile(r"probes unavailable", re.I)).first).to_be_visible()
    expect(item(page, "probe-row")).to_have_count(0)
    expect(page.get_by_role("button", name=re.compile(r"clear logs|delete|generate|run probe|^run ", re.I))).to_have_count(0)
    item(page, "nav-logs").tap()
    expect(row(page, "reader", 1)).to_be_visible()
    assert (INDEX, None) in host.requests and ("writer", 0) in host.requests


def filters(page, _host):
    writer = item(page, "writer-filter")
    severity = item(page, "severity-filter")
    search = item(page, "log-search")
    expect(severity).to_have_value("info")
    expect(row(page, "reader", 2)).to_be_visible()
    severity.select_option("debug")
    expect(row(page, "writer", 2)).to_be_visible()
    expect(row(page, "writer", 3)).to_have_count(0)
    writer.select_option("reader")
    severity.select_option("warn")
    expect(item(page, ROWS)).to_have_count(1)
    expect(row(page, "reader", 2)).to_be_visible()
    expect(item(page, "logs-count")).to_contain_text(re.compile(r"1.*(?:of|/)\s*5", re.I))
    search.fill("cAcHe")
    expect(row(page, "reader", 2)).to_be_visible()
    search.fill("READER")
    expect(row(page, "reader", 2)).to_be_visible()
    search.fill("missing")
    expect(item(page, ROWS)).to_have_count(0)
    expect(page.get_by_text(re.compile("no matching logs", re.I)).first).to_be_visible()
    item(page, "nav-traces").tap()
    item(page, "nav-logs").tap()
    expect(writer).to_have_value("reader")
    expect(severity).to_have_value("warn")
    expect(search).to_have_value("")


def copy_details(page, _host):
    latest = row(page, "writer", 1)
    expect(latest).to_be_visible()
    item(page, "log-search").focus()
    for _ in range(20):
        if latest.evaluate("el => document.activeElement === el"):
            break
        page.keyboard.press("Tab")
    expect(latest).to_be_focused()
    page.keyboard.press("Enter")
    copy = item(page, "copy-details")
    expect(copy).to_have_accessible_name("Copy Details")
    copy.press("Enter")
    expect(item(page, "copy-status")).to_contain_text(re.compile("copied", re.I))
    copied = json.loads(page.evaluate("window.testClipboard"))
    assert all(copied[key] == value for key, value in record(1, 180, "Cache failed", "error").items())
    assert copied["app"] == "writer"
    page.evaluate("window.testClipboardRefused = true")
    copy.tap()
    expect(item(page, "copy-status")).to_contain_text(re.compile(r"clipboard|couldn.t copy|refused", re.I))
    expect(item(page, "copy-status")).not_to_contain_text(re.compile(r"^copied", re.I))


def refresh(page, host):
    current = row(page, "writer", 1)
    expect(current).to_be_visible()
    item(page, "log-search").fill("cache")
    item(page, "writer-filter").select_option("writer")
    current.tap()
    host.logs["writer"].append(record(4, 240, "Cache recovered"))
    settle_round(page, lambda: page.clock.run_for(5000))
    expect(row(page, "writer", 4)).to_be_visible()
    expect(detail(page)).to_contain_text("Cache failed")
    expect(item(page, "log-search")).to_have_value("cache")
    expect(item(page, "writer-filter")).to_have_value("writer")
    assert ("writer", 3) in host.requests and ("reader", 2) in host.requests, host.requests


def visibility(page, host):
    expect(row(page, "writer", 1)).to_be_visible()
    host.hold = "writer"
    page.clock.run_for(5000)
    wait_for_held(page, host)
    assert len(host.held) == 1, host.requests
    before = host.requests[:]
    page.clock.run_for(5000)
    manual = item(page, "refresh")
    if manual.is_visible() and manual.is_enabled():
        manual.tap()
    assert host.requests == before, host.requests

    page.evaluate("window.setTestHidden(true)")
    host.release()
    page.clock.run_for(15000)
    assert host.requests == before, host.requests
    settle_round(page, lambda: page.evaluate("window.setTestHidden(false)"))
    assert host.requests.count((INDEX, None)) == before.count((INDEX, None)) + 1


def recovery(page, host):
    status = item(page, "read-status")
    retry = item(page, "retry")
    expect(status).to_contain_text(re.compile("unavailable|couldn.t|failed", re.I))
    expect(retry).to_be_visible()
    expect(page.get_by_text(re.compile(r"^no logs", re.I))).to_be_hidden()
    host.status.clear()
    retry.tap()
    expect(row(page, "writer", 1)).to_be_visible()
    row(page, "writer", 1).tap()
    host.status["writer"] = 503
    settle_round(page, lambda: page.clock.run_for(5000))
    expect(status).to_contain_text(re.compile(r"(could not|couldn.t|failed).*writer|writer.*(stale|unavailable)", re.I))
    expect(detail(page)).to_contain_text("Cache failed")
    expect(row(page, "writer", 1)).to_be_visible()
    host.status.clear()
    host.logs["writer"].append(record(4, 240, "Cache recovered"))
    retry.tap()
    expect(row(page, "writer", 4)).to_be_visible()
    expect(detail(page)).to_contain_text("Cache failed")


def loading(page, host):
    expect(page.get_by_text("Reading what was recorded")).to_be_visible()
    wait_for_held(page, host)
    assert host.held, host.requests
    host.release()
    expect(row(page, "writer", 1)).to_be_visible()
    expect(page.get_by_text("Reading what was recorded")).to_be_hidden()


def partial_outage(page, _host):
    expect(item(page, "read-status")).to_contain_text(re.compile(r"writer", re.I))
    expect(item(page, "retry")).to_be_visible()
    expect(page.get_by_text(re.compile(r"^No Logs$|node returned no records", re.I))).to_have_count(0)


def empty(page, _host):
    expect(page.get_by_text(re.compile(r"^no logs\b", re.I)).first).to_be_visible()
    expect(item(page, ROWS)).to_have_count(0)


def bound(page, _host):
    expect(item(page, ROWS)).to_have_count(300)
    expect(item(page, ROWS).first).to_contain_text("Entry 329")
    expect(item(page, ROWS).last).to_contain_text("Entry 030")
    expect(item(page, ROWS).filter(has_text="Entry 029")).to_have_count(0)
    expect(item(page, "logs-count")).to_contain_text(re.compile(r"300\+|300.*(?:330|newest|latest|limit)|(?:newest|latest|limit).*300", re.I))


def eviction(page, host):
    selected = row(page, "reader", 30)
    selected.tap()
    expect(detail(page)).to_contain_text("Entry 030")
    host.logs["reader"].append(record(330, 330, "Entry 330"))
    settle_round(page, lambda: page.clock.run_for(5000))
    expect(row(page, "reader", 330)).to_be_visible()
    expect(selected).to_have_count(0)
    expect(detail(page)).to_contain_text(re.compile(r"unavailable|no longer", re.I))
    expect(item(page, "copy-details")).to_be_hidden()


def revoked_writer(page, host):
    row(page, "writer", 1).tap()
    expect(item(page, "copy-details")).to_be_visible()
    host.status["writer"] = 403
    settle_round(page, lambda: page.clock.run_for(5000))
    expect(row(page, "writer", 1)).to_have_count(0)
    expect(item(page, "copy-details")).to_be_hidden()
    expect(page.get_by_text("Cache failed", exact=True)).to_have_count(0)
    expect(row(page, "reader", 2)).to_be_visible()
    permission_notice(page)


def revoked_session(page, host):
    row(page, "writer", 1).tap()
    expect(item(page, "copy-details")).to_be_visible()
    host.status[INDEX] = 401
    with page.expect_response(lambda response: response.url.endswith(INDEX) and response.status == 401):
        page.clock.run_for(5000)
    expect(item(page, ROWS)).to_have_count(0)
    expect(item(page, "copy-details")).to_be_hidden()
    expect(page.get_by_text("Cache failed", exact=True)).to_have_count(0)
    permission_notice(page)


def trace_row(page, call):
    return item(page, "trace-row").filter(has=page.locator(".call", has_text=re.compile(f"^{re.escape(call)}$")))


def open_search_trace(page):
    expect(item(page, "trace-row")).to_have_count(4)
    trace_row(page, "notes.search").tap()
    expect(item(page, "trace-title")).to_have_text("notes.search")


def traces_card(page, host):
    """The card's Trace route: newest first, the failure in words, the timeline on the trace's own scale, its logs."""
    expect(item(page, "nav-traces")).to_have_attribute("aria-current", "true")
    expect(item(page, "trace-row")).to_have_count(4)
    expect(item(page, "trace-row").locator(".call")).to_have_text(
        ["notes.search", "todos.list", "notes.list", "calculator.evaluate"])
    first = trace_row(page, "notes.search")
    for text in ("Notes", "284 ms", "09:41:08", "4 spans", "1 failed"):
        expect(first).to_contain_text(text)
    expect(trace_row(page, "todos.list")).not_to_contain_text("failed")
    expect(page.get_by_text("Stored in host memory")).to_be_visible()
    open_search_trace(page)
    trace = item(page, "trace-detail")
    for text in ("Notes · 284 ms · 4 spans", "09:41:08.215", SEARCH):
        expect(trace).to_contain_text(text)
    expect(item(page, "fault")).to_contain_text("Something in this trace failed.")
    expect(item(page, "fault")).to_contain_text("query_index timed out.")
    steps = item(page, "span-row")
    expect(steps).to_have_count(4)
    assert [steps.nth(i).get_attribute("data-depth") for i in range(4)] == ["0", "1", "2", "3"]
    for index, (name, layer, ms) in enumerate((("Search requested", "Page", "284 ms"), ("app.call", "Host", "267 ms"),
                                               ("notes.search", "Backend", "239 ms"), ("query_index", "Backend", "204 ms"))):
        for text in (name, layer, ms):
            expect(steps.nth(index)).to_contain_text(text)
    # Bars share the trace's own scale (decision 005): query_index starts at 48 of 284 ms and runs 204.
    track, bar = (steps.nth(3).locator(selector).bounding_box() for selector in (".track", ".bar"))
    assert abs((bar["x"] - track["x"]) / track["width"] - 48 / 284) < .01, (bar, track)
    assert abs(bar["width"] / track["width"] - 204 / 284) < .01, (bar, track)
    failed = steps.nth(3).locator(".step-name")
    assert failed.evaluate("el => getComputedStyle(el).color") != steps.nth(2).locator(".step-name").evaluate(
        "el => getComputedStyle(el).color")
    expect(steps.nth(3)).to_have_accessible_name(re.compile(r"query_index, Backend, Notes, 204 ms, starts at 48 milliseconds, failed"))
    expect(item(page, "trace-logs")).to_contain_text("Search index did not respond in time.")
    # A step's details open in place and close when it is chosen again (story 006).
    steps.nth(3).tap()
    details = item(page, "span-details")
    for text in ("Backend", "Failed", "+48 ms", QUERY_INDEX, "error", "timed out", "index"):
        expect(details).to_contain_text(text)
    steps.nth(3).tap()
    expect(details).to_have_count(0)
    # A picked log names its step and marks it in the timeline (story 007).
    item(page, "trace-log-row").tap()
    expect(item(page, "trace-log-details")).to_contain_text("query_index")
    expect(steps.nth(3)).to_have_attribute("aria-current", "true")
    item(page, "copy-details").tap()
    expect(item(page, "copy-status")).to_contain_text(re.compile("copied", re.I))
    copied = json.loads(page.evaluate("window.testClipboard"))
    assert copied["trace"] == SEARCH and copied["failed"] == 1
    assert [(step["name"], step["depth"]) for step in copied["spans"]] == [
        ("Search requested", 0), ("app.call", 1), ("notes.search", 2), ("query_index", 3)]
    assert copied["logs"][0]["message"] == "Search index did not respond in time."
    assert SEARCH in host.trace_requests and None in host.trace_requests


def trace_filters(page, host):
    """Failed and search combine and say how many match; search clears on switching views, Failed stays (stories 002, 003)."""
    expect(item(page, "trace-row")).to_have_count(4)
    item(page, "failed-filter").tap()
    expect(item(page, "failed-filter")).to_have_attribute("aria-pressed", "true")
    expect(item(page, "trace-row")).to_have_count(1)
    expect(item(page, "traces-count")).to_have_text("1 of 4 Traces")
    item(page, "trace-search-toggle").tap()
    search = item(page, "trace-search").get_by_role("searchbox")
    search.fill("TODO")
    expect(item(page, "trace-row")).to_have_count(0)
    expect(page.get_by_text("No Matching Traces")).to_be_visible()
    item(page, "failed-filter").tap()
    expect(item(page, "trace-row")).to_have_count(1)
    expect(trace_row(page, "todos.list")).to_be_visible()
    expect(item(page, "traces-count")).to_have_text("1 of 4 Traces")
    search.fill("notes")
    expect(item(page, "trace-row")).to_have_count(2)
    item(page, "failed-filter").tap()
    item(page, "nav-logs").tap()
    item(page, "nav-traces").tap()
    expect(item(page, "trace-search")).to_have_count(0)
    expect(item(page, "failed-filter")).to_have_attribute("aria-pressed", "true")
    expect(item(page, "trace-row")).to_have_count(1)


def log_to_trace(page, host):
    """Show Trace opens a log's trace with its step marked, clearing a filter that would hide it (story 011)."""
    expect(item(page, "trace-row")).to_have_count(4)
    item(page, "trace-search-toggle").tap()
    item(page, "trace-search").get_by_role("searchbox").fill("calculator")
    item(page, "nav-logs").tap()
    item(page, "writer-filter").select_option("notes")
    item(page, "severity-filter").select_option("debug")
    expect(row(page, "notes", 2)).to_be_visible()
    row(page, "notes", 2).tap()
    expect(item(page, "no-trace")).to_be_visible()
    expect(item(page, "show-trace")).to_have_count(0)
    row(page, "notes", 1).tap()
    expect(detail(page)).to_contain_text(SEARCH)
    item(page, "show-trace").tap()
    expect(item(page, "nav-traces")).to_have_attribute("aria-current", "true")
    expect(item(page, "trace-title")).to_have_text("notes.search")
    expect(item(page, "span-row").and_(page.locator(f'[data-span="{QUERY_INDEX}"]'))).to_have_attribute("aria-current", "true")
    expect(trace_row(page, "notes.search")).to_be_visible()
    # A trace the host no longer keeps is said so, and the window stays on the log.
    host.traces = [entry for entry in host.traces if entry["trace"] != SEARCH]
    item(page, "nav-logs").tap()
    row(page, "notes", 1).tap()
    item(page, "show-trace").tap()
    expect(item(page, "link-notice")).to_contain_text(re.compile("no longer kept", re.I))
    expect(item(page, "nav-logs")).to_have_attribute("aria-current", "true")
    expect(detail(page)).to_contain_text("Search index did not respond in time.")


def show_sidebar(page):
    if not item(page, "sidebar").is_visible():
        item(page, "sidebar-toggle").tap()
    expect(item(page, "sidebar")).to_be_visible()


def choose_probe(page, probe):
    """Choose a probe in the Try It list, going back to the list first on a phone."""
    if not item(page, "probe-list").is_visible():
        item(page, "detail-back").tap()
    row = item(page, "probe-row").and_(page.locator(f'[data-probe="{probe}"]'))
    row.tap()
    expect(item(page, "probe-detail")).to_have_attribute("data-probe", probe)
    return row


def probes(page, host):
    """Try It (story 013) on a provider with probes: one at a time, a result with Show Trace, Render Error asks first."""
    traced = []
    page.on("pageerror", lambda error: traced.append(str(error)))
    expect(item(page, "trace-row")).to_have_count(4)
    show_sidebar(page)
    target_size(item(page, "nav-probes"))
    item(page, "nav-probes").tap()
    expect(item(page, "nav-probes")).to_have_attribute("aria-current", "true")
    expect(page.locator("#list-title")).to_have_text("Try It")
    expect(item(page, "probe-row")).to_have_count(3)
    expect(item(page, "probe-row").locator(".ui-list-title")).to_have_text(["Probe", "Failing Probe", "Render Error"])
    if page.viewport_size["width"] >= 700:
        expect(page.get_by_text("Run a Probe").first).to_be_visible()

    # Only one probe runs at a time; the others say so (story 013).
    host.hold_probe = True
    choose_probe(page, "ok")
    expect(page.locator("#detail-title")).to_have_text("Probe")
    expect(item(page, "probe-detail")).to_contain_text("Calls a sample operation that answers.")
    run = item(page, "probe-run")
    hit_size(run)
    expect(run).to_have_text("Run Probe")
    run.tap()
    expect(run).to_have_text("Running…")
    expect(run).to_be_disabled()
    expect(item(page, "probe-status")).to_contain_text("The trace appears under Traces in a moment.")
    for _ in range(100):
        if host.held_probes:
            break
        page.wait_for_timeout(50)
    assert host.probe_requests == [{"fail": False}], host.probe_requests
    choose_probe(page, "failing")
    expect(item(page, "probe-run")).to_have_text("Run Failing Probe")
    expect(item(page, "probe-run")).to_be_disabled()
    expect(item(page, "probe-status")).to_have_text("Another probe is running. One runs at a time.")
    host.release_probes()
    expect(item(page, "probe-run")).to_be_enabled()
    expect(item(page, "probe-status")).to_have_count(0)

    # A finished probe shows its result, and Show Trace opens the trace it recorded.
    row = choose_probe(page, "ok")
    expect(item(page, "probe-result")).to_contain_text("Answered: 3 units")
    expect(item(page, "probe-result")).to_contain_text("Finished")
    if page.viewport_size["width"] >= 700:
        expect(row).to_contain_text("Answered: 3 units")
    target_size(item(page, "probe-show-trace"))
    item(page, "probe-show-trace").tap()
    expect(page.locator("#detail-title")).to_have_text("Trace")
    expect(item(page, "trace-title")).to_have_text("_probe")
    expect(item(page, "fault")).to_have_count(0)
    expect(item(page, "trace-logs")).to_contain_text("Probe ran")
    if not item(page, "logs-pane").is_visible():
        item(page, "detail-back").tap()
    expect(trace_row(page, "_probe")).to_have_count(1)
    expect(item(page, "trace-row")).to_have_count(5)

    # A failing probe's backend raises on purpose: the result is said in red and the trace counts the failure.
    show_sidebar(page)
    item(page, "nav-probes").tap()
    choose_probe(page, "failing")
    item(page, "probe-run").tap()
    result = item(page, "probe-result")
    expect(result).to_contain_text("The probe failed on purpose")
    expect(result.locator('[data-tone="red"]')).to_have_text("The probe failed on purpose")
    assert host.probe_requests[-1] == {"fail": True}, host.probe_requests

    # Render Error asks first and says how to recover (decision 009); Cancel runs nothing.
    choose_probe(page, "render")
    expect(item(page, "probe-detail")).to_contain_text("Reload the window to recover.")
    item(page, "probe-run").tap()
    alert = item(page, "render-alert")
    expect(alert).to_be_visible()
    expect(alert).to_contain_text("Break This Page on Purpose?")
    expect(alert).to_contain_text("Reload the window to recover.")
    hit_size(item(page, "render-cancel"))
    item(page, "render-cancel").tap()
    expect(alert).to_be_hidden()
    expect(item(page, "probe-run")).to_be_focused()
    assert len(host.probe_requests) == 2, host.probe_requests
    item(page, "probe-run").tap()
    expect(alert).to_be_visible()
    with page.expect_event("pageerror") as broken:
        item(page, "render-run").tap()
    assert "on purpose" in str(broken.value), broken.value
    assert host.probe_requests[-1] == {"fail": False}, host.probe_requests
    assert traced and all("on purpose" in error for error in traced), traced


def trace_layout(page, _host, artifacts=None):
    """The card's Trace route at every width: list, detail and the phone's stack with Back to the list."""
    width = page.viewport_size["width"]
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    open_search_trace(page)
    expect(item(page, "fault")).to_be_visible()
    target_size(item(page, "copy-details"))
    for identifier in ("failed-filter", "trace-search-toggle"):
        if width >= 700:
            target_size(item(page, identifier))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if artifacts:
        page.evaluate("document.activeElement?.blur()")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=artifacts, animations="disabled", caret="hide")
    if width < 700:
        expect(item(page, "logs-pane")).to_be_hidden()
        item(page, "detail-back").tap()
        expect(trace_row(page, "notes.search")).to_be_focused()
    else:
        expect(item(page, "logs-pane")).to_be_visible()


def target_size(locator):
    expect(locator).to_be_visible()
    dimensions = locator.bounding_box()
    identifier = locator.get_attribute("data-testid")
    assert dimensions["height"] >= 44 and dimensions["width"] >= 44, (
        f"{identifier} measures {dimensions['width']:.1f} × {dimensions['height']:.1f} CSS pixels. "
        "Expected at least 44 × 44."
    )


def hit_size(locator):
    """A capsule drawn 34 tall still takes touches 44 tall: probe the points 22 above and below its centre."""
    expect(locator).to_be_visible()
    reached = locator.evaluate("""el => {
      const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
      return [y - 21.5, y + 21.5].every(at => el.contains(document.elementFromPoint(x, at))) && r.width >= 44;
    }""")
    assert reached, f"{locator.get_attribute('data-testid')} does not take touches 44 × 44"


def require_outside_tab_order(page, identifier):
    # Include wraparound so a hidden section cannot leave orphaned tab stops.
    for _ in range(14):
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.dataset.testid") != identifier


def layout(page, _host, artifacts=None):
    width = page.viewport_size["width"]
    sidebar = item(page, "sidebar")
    toggle = item(page, "sidebar-toggle")
    logs = item(page, "logs-pane")
    log_detail = item(page, "detail-pane")
    latest = row(page, "writer", 1)
    expect(logs).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width >= 900:
        expect(sidebar).to_be_visible()
        expect(log_detail).to_be_visible()
        # The approved card's dividers, 182 and 493 at 1032 wide, scaled up on a desktop.
        sidebar_width = min(280, max(176, width * .176))
        list_width = min(340, max(280, width * .302))
        assert abs(logs.bounding_box()["x"] - sidebar_width) <= 1
        assert abs(log_detail.bounding_box()["x"] - sidebar_width - list_width) <= 1
    else:
        expect(sidebar).to_be_hidden()
        if width >= 700:
            assert abs(log_detail.bounding_box()["x"] - 360) <= 1
        expect(toggle).to_have_accessible_name(re.compile(r"\S"))
        target_size(toggle)
        toggle.tap()
    expect(page.get_by_role("navigation", name=re.compile(r"\S")).first).to_be_visible()
    target_size(item(page, "nav-logs"))
    target_size(item(page, "nav-probes"))
    item(page, "nav-logs").tap()
    if width < 900:
        expect(sidebar).to_be_hidden()
        require_outside_tab_order(page, "nav-traces")
    for identifier in ("refresh", "log-search", "writer-filter", "severity-filter"):
        target_size(item(page, identifier))
        expect(item(page, identifier)).to_have_accessible_name(re.compile(r"\S"))
    target_size(latest)
    latest.tap()
    expect(log_detail).to_be_visible()
    expect(detail(page)).to_contain_text("Cache failed")
    target_size(item(page, "copy-details"))
    if artifacts:
        page.evaluate("document.activeElement?.blur()")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=artifacts, animations="disabled", caret="hide")
    if width < 700:
        expect(logs).to_be_hidden()
        require_outside_tab_order(page, ROWS)
        back = item(page, "detail-back")
        expect(back).to_have_accessible_name(re.compile(r"\S"))
        target_size(back)
        back.tap()
        expect(latest).to_be_focused()
        expect(logs).to_be_visible()
        expect(log_detail).to_be_hidden()
    else:
        expect(logs).to_be_visible()


CAPABLE = {"traces_card", "trace_filters", "log_to_trace", "trace_layout", "probes"}


def run(browser, origin, assets, check, viewport, scheme, capture=None):
    host = Operator(traces=check.__name__ in CAPABLE)
    if check in (empty, partial_outage):
        host.logs = {"reader": [], "writer": []}
    if check is partial_outage:
        host.status["writer"] = 503
    if check is loading:
        host.hold = "writer"
    if check is recovery:
        host.status[INDEX] = 503
    if check in (bound, eviction):
        host.logs = {
            writer: [record(i, i, f"Entry {i:03}") for i in range(offset, 330, 2)]
            for writer, offset in (("reader", 0), ("writer", 1))
        }
    context = browser.new_context(viewport=viewport, color_scheme=scheme, has_touch=True, timezone_id="UTC")
    try:
        page = context.new_page()
        page.set_default_timeout(5000)
        page.clock.install()
        page.add_init_script("""
            let testHidden = false;
            for (const key of ['hidden', 'visibilityState']) {
                Object.defineProperty(document, key, {
                    get: () => key === 'hidden' ? testHidden : testHidden ? 'hidden' : 'visible',
                });
            }
            window.setTestHidden = (hidden) => {
                testHidden = hidden;
                document.dispatchEvent(new Event('visibilitychange'));
            };
            Object.defineProperty(navigator, 'clipboard', {
                value: { async writeText(value) {
                    if (window.testClipboardRefused) throw new Error('Test clipboard refusal');
                    window.testClipboard = value;
                } },
            });
        """)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("response", lambda response: errors.append(f"{response.status} {response.url}")
                if response.status >= 400 and not response.url.startswith((f"{origin}/api/", f"{origin}{PROBE}")) else None)
        context.route("**/*", lambda route: host.route(route, origin, assets))
        page.goto(f"{origin}{MOUNT}")
        if check in (layout, trace_layout):
            check(page, host, capture)
        else:
            check(page, host)
        background = item(page, "workspace").evaluate("""el => {
          for (const surface of [el, document.body, document.documentElement]) {
            const color = getComputedStyle(surface).backgroundColor;
            if (color !== 'rgba(0, 0, 0, 0)') return color;
          }
          return '';
        }""")
        red, green, blue = map(int, re.findall(r"\d+", background)[:3])
        assert (max(red, green, blue) < 128) == (scheme == "dark"), background
        assert not host.rejected, host.rejected
        # Only a provider that reports trace reads is asked for them.
        assert host.capable or not host.trace_requests, host.trace_requests
        assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")
        # Only a provider that reports probes is asked to run one.
        assert host.probes or not host.probe_requests, host.probe_requests
        if check is probes:
            # Render Error breaks the page on purpose (story 013); nothing else may fail.
            errors = [error for error in errors if "on purpose" not in error]
        assert not errors, errors
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", choices=("chromium", "webkit"), required=True)
    parser.add_argument("--public-dir", type=Path, required=True)
    parser.add_argument("--browser-executable", type=Path)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(parents=True, exist_ok=True)
    if not (args.public_dir / "index.html").is_file():
        parser.error("the extracted public directory is missing index.html")
    assets = {
        f"{MOUNT}/{asset.relative_to(args.public_dir).as_posix()}"
        for asset in args.public_dir.rglob("*") if asset.is_file()
    }
    cases = [(check, WIDE, "light") for check in (
        browse, filters, copy_details, refresh, visibility, loading, recovery, partial_outage, empty, bound, eviction,
        revoked_writer, revoked_session,
    )] + [(layout, {"width": width, "height": height}, scheme)
          for width, height in VIEWPORTS for scheme in ("light", "dark")] + [
        (check, WIDE, "light") for check in (traces_card, trace_filters, log_to_trace)] + [
        (probes, {"width": width, "height": height}, "light") for width, height in ((1100, 700), (834, 1194), (393, 852))] + [
        (trace_layout, {"width": width, "height": height}, scheme) for width, height in VIEWPORTS for scheme in ("light", "dark")]
    failures = []
    with serve(args.public_dir) as origin, sync_playwright() as playwright:
        browser = getattr(playwright, args.browser).launch(executable_path=args.browser_executable)
        try:
            for check, viewport, scheme in cases:
                label = f"{args.browser}: {check.__name__} ({viewport['width']}, {scheme})"
                try:
                    prefix = "trace-" if check is trace_layout else ""
                    capture = args.screenshots and args.screenshots / f"{prefix}{viewport['width']}-{scheme}.png"
                    run(browser, origin, assets, check, viewport, scheme, capture)
                    print(f"{label} passed", flush=True)
                except Exception as failure:
                    failures.append(f"{label}\n{failure}")
        finally:
            browser.close()
    if failures:
        raise AssertionError("\n\n".join(failures))


if __name__ == "__main__":
    main()
