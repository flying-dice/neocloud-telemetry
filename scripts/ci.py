#!/usr/bin/env python3
"""Run this repo's CI: the steps GitHub Actions runs, in the same order, here.

    npm run ci                              every job, cheapest step first; stops at the first failure
    npm run ci -- --job verify              one job: verify, seal, browser or package
    npm run ci -- --browser webkit          only the webkit browser checks
    npm run ci -- --docker                  run the browser checks in the official Playwright image

The workflows call this script, so a green local run is a green CI run. The repo declares its CI
environment once: Node in .nvmrc, Python in .python-version, browser test packages in
tests/browser/requirements.txt, and its steps and pinned downloads in scripts/ci.json.

This file is the same in every NeoCloud app. Change it in neocloud-app-template, then copy it.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "scripts" / "ci.json").read_text(encoding="utf-8"))
IN_CI = os.environ.get("GITHUB_ACTIONS") == "true"
LINUX_X64 = sys.platform == "linux" and platform.machine() in ("x86_64", "AMD64")
BROWSER = CONFIG.get("browser") or {}
BROWSERS = BROWSER.get("browsers", [])
REQUIREMENTS = ROOT / "tests" / "browser" / "requirements.txt"


class Skip(Exception):
    """The step does not run here; the message says why."""


class Failed(Exception):
    """The step ran and failed; the message says how."""


def say(text=""):
    print(text, flush=True)


def cache_dir():
    if IN_CI:
        return Path(os.environ["RUNNER_TEMP"]) / "ci-cache"
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return base / "neocloud-ci"


def run(command, *, retries=1, capture=False, cwd=ROOT, env=None):
    """Run a command, echoing it. Retry network-bound commands. Return stdout when captured."""
    executable = shutil.which(command[0]) or command[0]
    say("$ " + " ".join(str(part) for part in command))
    for attempt in range(1, retries + 1):
        result = subprocess.run(
            [executable, *command[1:]], cwd=cwd, env=env, text=True,
            stdout=subprocess.PIPE if capture else None,
        )
        if capture and result.stdout:
            sys.stdout.write(result.stdout)
            sys.stdout.flush()
        if result.returncode == 0:
            return result.stdout or ""
        if attempt < retries:
            say(f"  exited {result.returncode}; retrying in {5 * attempt}s ({attempt}/{retries - 1})")
            time.sleep(5 * attempt)
    raise Failed(f"{Path(str(command[0])).name} {' '.join(str(part) for part in command[1:3])} ... exited {result.returncode}")


def last_line(output):
    lines = [line for line in output.splitlines() if line.strip()]
    if not lines:
        raise Failed("the packager printed no archive path")
    return Path(lines[-1].strip())


class NoAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Send the GitHub token to GitHub only, never to the storage host a release download redirects to."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            new.remove_header("Authorization")
        return new


def download(name):
    """Fetch a pinned download from scripts/ci.json once, check its sha256 and cache it under its own name."""
    spec = CONFIG["downloads"][name]
    url, sha256 = spec["url"], spec["sha256"]
    target = cache_dir() / "downloads" / sha256[:16] / url.rsplit("/", 1)[-1]
    partial = target.with_name(target.name + ".part")
    if target.is_file() and _sha256(target) == sha256:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(NoAuthOnRedirect)
    request = urllib.request.Request(url, headers={"User-Agent": "neocloud-ci"})
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token and urllib.parse.urlsplit(url).hostname in ("github.com", "api.github.com"):
        request.add_header("Authorization", f"Bearer {token}")
    say(f"$ download {url}")
    for attempt in range(1, 4):
        try:
            with opener.open(request, timeout=60) as response, open(partial, "wb") as out:
                shutil.copyfileobj(response, out)
            break
        except OSError as error:
            if attempt == 3:
                raise Failed(f"could not download {url}: {error}")
            say(f"  {error}; retrying in {5 * attempt}s")
            time.sleep(5 * attempt)
    actual = _sha256(partial)
    if actual != sha256:
        raise Failed(f"{url} has sha256 {actual}, expected {sha256}")
    partial.replace(target)
    if spec.get("executable"):
        target.chmod(0o755)
    return target


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def declared(name):
    path = ROOT / name
    return path.read_text(encoding="utf-8").strip().lstrip("v") if path.is_file() else None


def extract(archive, into):
    shutil.rmtree(into, ignore_errors=True)
    into.mkdir(parents=True)
    with tarfile.open(archive) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(into, filter="data")
        else:
            tar.extractall(into)
    if not (into / "public").is_dir():
        raise Failed(f"{archive.name} has no public/ directory")
    return into / "public"


class Run:
    def __init__(self, args):
        self.args = args
        self.out = args.out
        self.tag = args.tag
        self.archives = {}
        self.has_node = builds_with_node()

    def expand(self, command, **extra):
        values = {"tag": self.tag, "out": str(self.out), "app": CONFIG["app"], "python": sys.executable, **extra}
        for name in CONFIG.get("downloads", {}):
            if "{" + name + "}" in " ".join(command):
                values[name] = str(download(name))
        expanded = [part.format(**values) for part in command]
        if expanded and expanded[0] == "python":
            expanded[0] = sys.executable
        return expanded

    # Steps. Each returns a short note for the summary, raises Skip with its reason, or raises Failed.

    def step_env(self):
        notes = []
        mismatch = []
        python = f"{sys.version_info.major}.{sys.version_info.minor}"
        want = declared(".python-version")
        notes.append(f"python {platform.python_version()} (.python-version {want or 'missing'})")
        if want and python != want:
            mismatch.append(f"python {python} is not .python-version {want}")
        if self.has_node and self.needs_node():
            want = declared(".nvmrc")
            try:
                have = subprocess.run(["node", "--version"], capture_output=True, text=True, check=True).stdout.strip()
            except (OSError, subprocess.CalledProcessError):
                raise Failed("node is not on PATH; install the version in .nvmrc")
            notes.append(f"node {have} (.nvmrc {want or 'missing'})")
            if want and have.lstrip("v").split(".")[0] != want.split(".")[0]:
                mismatch.append(f"node {have} is not .nvmrc {want}")
        if mismatch and IN_CI:
            raise Failed("; ".join(mismatch))
        return "; ".join(notes) + ("; WARNING: " + "; ".join(mismatch) if mismatch else "")

    def needs_node(self):
        return any(step in self.plan for step in ("install", "build"))

    def step_requirements(self):
        run(self.expand(CONFIG["requirements"]))

    def step_install(self):
        run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], retries=2)

    def step_build(self):
        run(["npm", "run", "build"])

    def step_checks(self):
        for command in CONFIG["checks"]:
            run(self.expand(command))

    def step_tests(self):
        run(self.expand(CONFIG["tests"]))

    def step_package(self):
        self.out.mkdir(parents=True, exist_ok=True)
        self.archives["release"] = last_line(run(self.expand(CONFIG["package"]), capture=True))
        return self.archives["release"].name

    def step_seal(self):
        if not LINUX_X64:
            raise Skip("the pinned neoc CLI is a Linux x86_64 binary: run npm run ci in WSL 2")
        self.out.mkdir(parents=True, exist_ok=True)
        sealed = last_line(run(self.expand(CONFIG["seal"]), capture=True))
        self.archives["sealed"] = sealed
        if CONFIG.get("sealed_carries_build"):
            public = ROOT / "app" / "public"
            with tarfile.open(sealed) as tar:
                for path in sorted(p for p in public.rglob("*") if p.is_file()):
                    name = path.relative_to(ROOT / "app").as_posix()
                    member = tar.extractfile(name)
                    if member is None or member.read() != path.read_bytes():
                        raise Failed(f"{sealed.name} does not carry the built {name}")
        return sealed.name

    def step_reproduce(self):
        if "seal" in CONFIG and not LINUX_X64:
            raise Skip("the pinned neoc CLI is a Linux x86_64 binary: run npm run ci in WSL 2")
        built = []
        for name in ("first", "second"):
            out = self.out / "reproduce" / name
            shutil.rmtree(out, ignore_errors=True)
            commands = [CONFIG["package"]] + ([CONFIG["seal"]] if "seal" in CONFIG else [])
            for command in commands:
                run(self.expand(command, out=str(out)), capture=True)
            built.append({p.name: _sha256(p) for p in out.iterdir()})
        if built[0] != built[1]:
            raise Failed(f"two builds of {self.tag} differ: {built[0]} vs {built[1]}")
        return "two builds are byte-identical"

    def browser_public(self):
        """The public directory the browser check exercises, as CI does for this app."""
        if self.args.archive:
            return extract(self.args.archive, self.out / "browser-assets")
        source = BROWSER.get("assets", "build")
        if source == "build":
            return None
        if source not in self.archives:
            raise Skip(f"no {source} archive was built here")
        return extract(self.archives[source], self.out / f"{source}-assets")

    def step_browser(self, name):
        if sys.platform == "win32" and not self.args.docker:
            raise Skip("CI runs the browser checks on Linux: run npm run ci in WSL 2 (or add --docker)")
        public = self.browser_public()
        check = [part.format(browser=name) for part in BROWSER["check"]]
        if self.args.docker:
            return self.browser_in_docker(name, check, public)
        python = self.browser_venv()
        flags = ["--with-deps"] if self.args.with_deps else []
        run([python, "-m", "playwright", "install", *flags, name], retries=3)
        command = [python if part == "python" else part for part in check]
        if public is not None:
            command += ["--public-dir", str(public)]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            run(command, env=env)
        except Failed:
            if sys.platform == "linux" and not IN_CI:
                say("  If the browser could not start, its system libraries are missing: either run\n"
                    f"  sudo {python} -m playwright install-deps {name}, or rerun with --docker.")
            raise

    def browser_venv(self):
        stamp = hashlib.sha256(REQUIREMENTS.read_bytes() + sys.version.encode()).hexdigest()[:12]
        venv = cache_dir() / f"venv-{stamp}"
        python = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        if not python.is_file():
            shutil.rmtree(venv, ignore_errors=True)
            try:
                run([sys.executable, "-m", "venv", str(venv)])
            except Failed:
                raise Failed("python could not make a virtual environment: install python3-venv, or rerun with --docker")
            run([str(python), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", str(REQUIREMENTS)], retries=3)
        return str(python)

    def browser_in_docker(self, name, check, public):
        pins = [line.split("==", 1)[1].strip() for line in REQUIREMENTS.read_text().splitlines()
                if line.strip().lower().startswith("playwright==")]
        if not pins:
            raise Failed("tests/browser/requirements.txt must pin playwright==X.Y.Z for --docker")
        image = f"mcr.microsoft.com/playwright/python:v{pins[0]}-noble"
        if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode != 0:
            run(["docker", "pull", image], retries=3)
        mounts = ["-v", f"{ROOT}:/work:ro"]
        args = [part for part in check[1:]]
        if public is not None:
            mounts += ["-v", f"{public}:/public:ro"]
            args += ["--public-dir", "/public"]
        # The container is thrown away, so the packages go straight into its Python.
        script = ('pip install --disable-pip-version-check --root-user-action=ignore -q -r tests/browser/requirements.txt'
                  ' && exec python "$@"')
        run(["docker", "run", "--rm", "--init", "--ipc=host", *mounts, "-w", "/work",
             "-e", "PYTHONDONTWRITEBYTECODE=1", image, "bash", "-c", script, "ci", *args])
        return f"in {image}"


def builds_with_node():
    """Whether the app has browser assets to install and build with npm."""
    package = ROOT / "package.json"
    return package.is_file() and "build" in json.loads(package.read_text(encoding="utf-8")).get("scripts", {})


def plan_for(args):
    """The steps a job runs, in CI order: cheapest first."""
    has = lambda key: key in CONFIG  # noqa: E731
    node = builds_with_node()
    verify = ["env"]
    verify += ["requirements"] if has("requirements") else []
    verify += ["install", "build"] if node else []
    verify += ["checks"] if has("checks") else []
    verify += ["tests"] if has("tests") else []
    verify += ["package"] if has("package") else []
    verify += ["seal"] if has("seal") else []
    verify += ["reproduce"] if CONFIG.get("reproducible") else []
    browsers = [args.browser] if args.browser else BROWSERS
    browser_steps = [f"browser {name}" for name in browsers]
    if args.job == "verify":
        return verify
    if args.job == "seal":
        return ["env"] + (["install", "build"] if node else []) + ["seal"]
    if args.job == "package":
        return [step for step in verify if step in ("env", "install", "build", "package", "seal")]
    if args.job == "browser":
        if args.archive:
            return ["env"] + browser_steps
        assets = BROWSER.get("assets", "build")
        steps = ["env"] + (["install", "build"] if node and BROWSER.get("build", True) else [])
        steps += {"release": ["package"], "sealed": ["seal"]}.get(assets, [])
        return steps + browser_steps
    return verify + browser_steps


def summary(results, started):
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except OSError:
        commit, dirty = "unknown", ""
    where = "in CI" if IN_CI else "locally"
    lines = [f"Ran {where}: {ROOT.name} at {commit or 'unknown'}{' plus uncommitted changes' if dirty else ''}, "
             f"{platform.system()} {platform.machine()}, {time.time() - started:.0f}s"]
    for name, status, note, seconds in results:
        timing = f"{seconds:4.0f}s" if seconds is not None else "     "
        lines.append(f"  {status:<8} {name:<17} {timing}  {note}".rstrip())
    text = "\n".join(lines)
    say("\n" + text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
            file.write("```\n" + text + "\n```\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--job", choices=("all", "verify", "seal", "package", "browser"), default="all")
    parser.add_argument("--browser", choices=BROWSERS or None, help="run the browser checks for this browser only")
    parser.add_argument("--archive", type=Path, help="exercise the public assets of this built archive (CI hands the browser job its archive)")
    parser.add_argument("--docker", action="store_true", help="run the browser checks in the Playwright image pinned by tests/browser/requirements.txt")
    parser.add_argument("--with-deps", action="store_true", help="let Playwright install the browser's system packages (needs root; CI passes it on Linux)")
    default_tag = os.environ["GITHUB_REF_NAME"] if os.environ.get("GITHUB_REF_TYPE") == "tag" else "v0.0.0-ci"
    parser.add_argument("--tag", default=default_tag, help=f"the release tag to package (default {default_tag})")
    default_out = Path(os.environ["RUNNER_TEMP"]) / "ci-out" if IN_CI else Path(tempfile.gettempdir()) / "neocloud-ci" / CONFIG["app"]
    parser.add_argument("--out", type=Path, default=default_out, help=f"where archives go (default {default_out})")
    args = parser.parse_args()
    if args.browser and args.job not in ("all", "browser"):
        parser.error("--browser selects browser checks; use it with --job browser or alone")
    if args.browser:
        args.job = "browser"
    args.out = args.out.resolve()
    if args.archive:
        args.archive = args.archive.resolve()

    started = time.time()
    session = Run(args)
    session.plan = plan_for(args)
    if not args.archive:  # a handed-in archive may live in a previous run's output
        shutil.rmtree(args.out, ignore_errors=True)
    results, failed = [], False
    for step in session.plan:
        if failed:
            results.append((step, "skipped", "an earlier step failed", None))
            continue
        say(f"\n== {step}")
        began = time.time()
        try:
            if step.startswith("browser "):
                note = session.step_browser(step.split(" ", 1)[1])
            else:
                note = getattr(session, "step_" + step)()
            results.append((step, "pass", note or "", time.time() - began))
        except Skip as reason:
            results.append((step, "skipped", str(reason), None))
        except Failed as error:
            results.append((step, "FAIL", str(error), time.time() - began))
            failed = True
    summary(results, started)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
