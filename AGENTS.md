# Working in a NeoCloud app

Start every product change in the [requirements vault](requirements/index.md). Read the relevant stories, decisions and acceptance criteria before opening implementation files. For a port, transfer the source vault and record product clarifications there. Follow the [Product Requirements and UX Design process](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874049).

For UI changes, build the native SwiftUI prototype, verify it on the target iPhone and iPad simulators, capture the PNG baselines and record an independent review before building the web UI. Follow the [SwiftUI Prototyping Skill](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47906817) and the [Framework7 v9 Implementation Standard](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47972369).

## NeoCloud app migration approval

For the [NeoCloud app migration](https://flying-dice.atlassian.net/browse/NEOC-580), prepare each app’s OS 27 SwiftUI prototype and independently reviewed iPhone and iPad baselines. Present one review packet for all 15 product apps, with the requirements, baseline screenshots and open design decisions. Record the product owner’s explicit approval and the approved packet link in NEOC-580 before starting any app implementation in the batch. Independent review establishes readiness for the product owner’s decision. Follow the [Product Requirements and UX Design process](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874049).

Use GitHub Actions to build and publish release archives. Verify an install on a scratch NeoCloud node with the permissions declared in the app manifest before registering an app in the shared catalog.
