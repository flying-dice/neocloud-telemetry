# Working in a NeoCloud app

Start every product change in the [requirements vault](requirements/index.md). Read the relevant stories, decisions and acceptance criteria before opening implementation files. For a port, transfer the source vault and record product clarifications there. Follow the [Product Requirements and UX Design process](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874049).

For UI changes, build the native SwiftUI prototype, verify it on the target iPhone and iPad simulators, capture the PNG baselines and record an independent review before building the web UI. Follow the [SwiftUI Prototyping Skill](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47906817) and the [Framework7 v9 Implementation Standard](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47972369).

## NeoCloud app migration approval

For the [NeoCloud app migration](https://flying-dice.atlassian.net/browse/NEOC-580), prepare each app’s OS 27 SwiftUI prototype and independently reviewed iPhone and iPad baselines. Present one review packet for all 15 product apps, with the requirements, baseline screenshots and open design decisions. Record the product owner’s explicit approval and the approved packet link in NEOC-580 before starting any app implementation in the batch. Independent review establishes readiness for the product owner’s decision. Follow the [Product Requirements and UX Design process](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874049).

Use GitHub Actions to build and publish release archives. Verify an install on a scratch NeoCloud node with the permissions declared in the app manifest before registering an app in the shared catalog.

## Before you push: run CI locally

Run `npm run ci` before every push. The GitHub workflows call the same `scripts/ci.py`, so it runs exactly what CI runs: cheapest step first, stopping at the first failure. It ends with a “Ran locally” summary: the commit, then each step as pass, FAIL or skipped with the reason. `npm run ci -- --help` lists the flags that run one job or one browser.

- **On Windows**, the host run covers install, build, checks and packaging. Run the Linux browser checks (chromium **and** webkit, as CI does) and the sealed packaging in WSL 2. Use a clone in the Linux file system (`git clone -c core.autocrlf=input <url> ~/src/<repo>`) so files keep LF line endings: a CRLF checkout breaks scripts with `bash\r`. If WSL lacks Playwright’s system libraries and you can’t install them with sudo, run `npm run ci -- --docker`. The browser checks then run in the official Playwright image that `tests/browser/requirements.txt` pins.
- **Push once.** If CI still fails, reproduce the failure locally before you fix it. Don’t debug by pushing.
- **A red push holds the deployment.** The hourly vos-dev updater installs a GitHub release only if the tag’s commit is `main` HEAD and push CI for `release.yml` and `browser.yml` succeeded on it. Svelte apps also need the built release assets. So a red push means the deployment doesn’t update.
- **Declare the CI environment once.** Node is in `.nvmrc`, Python in `.python-version`, browser test packages in `tests/browser/requirements.txt`, and the steps and pinned downloads in `scripts/ci.json`. The workflows keep only triggers, permissions, the matrix, secrets, artifacts and release publishing. `scripts/ci.py` is identical in every NeoCloud app: change it in `neocloud-app-template`, then copy it.
- **Boy-scout.** Process fixes a change runs into, such as a flaky step, a missing pin or a stale instruction, stay in that change.
