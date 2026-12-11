"""Check the sealed Telemetry UI against controlled read-only node responses."""

import argparse
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from fixture import INDEX, MOUNT, Operator, record, serve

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
    expect(page.get_by_role("button", name=re.compile(r"clear logs|delete|generate|run probe", re.I))).to_have_count(0)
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
    page.wait_for_function("window.testWriterRequestHeld === true")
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
    page.wait_for_function("window.testWriterRequestHeld === true")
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


def target_size(locator):
    expect(locator).to_be_visible()
    dimensions = locator.bounding_box()
    identifier = locator.get_attribute("data-testid")
    assert dimensions["height"] >= 44 and dimensions["width"] >= 44, (
        f"{identifier} measures {dimensions['width']:.1f} × {dimensions['height']:.1f} CSS pixels. "
        "Expected at least 44 × 44."
    )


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
        portrait = page.viewport_size["height"] > width
        sidebar_width = min(240, max(176, width * .18)) if portrait else min(280, max(200, width * .286))
        list_width = min(380, max(280, width * .343)) if portrait else min(340, max(280, width * .34))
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


def run(browser, origin, assets, check, viewport, scheme, capture=None):
    host = Operator()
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
                if response.status >= 400 and not response.url.startswith(f"{origin}/api/") else None)
        context.route("**/*", lambda route: host.route(route, origin, assets))
        page.goto(f"{origin}{MOUNT}")
        if check is layout:
            layout(page, host, capture)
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
        assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")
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
          for width, height in VIEWPORTS for scheme in ("light", "dark")]
    failures = []
    with serve(args.public_dir) as origin, sync_playwright() as playwright:
        browser = getattr(playwright, args.browser).launch(executable_path=args.browser_executable)
        try:
            for check, viewport, scheme in cases:
                label = f"{args.browser}: {check.__name__} ({viewport['width']}, {scheme})"
                try:
                    capture = args.screenshots and args.screenshots / f"{viewport['width']}-{scheme}.png"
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
