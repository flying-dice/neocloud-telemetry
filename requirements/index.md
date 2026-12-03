---
type: requirements-index
status: "DRAFT"
---

# NeoCloud app starter requirements

A developer can generate a fresh repository, change the app identity in `app/neocloud.json`, and publish a working app through the NeoCloud catalog.

## Acceptance criteria

- A tagged build creates a versioned release archive with `neocloud.json` at its root. The manifest version matches the tag.
- The release installs through the catalog with its declared permissions. Its HTTP endpoint returns `{"status":"ok"}` at `/` and `/api/health`.
- Each generated repository has an independent identity and can publish through GitHub Actions using its repository token.

Replace this starter vault with the app's product requirements before implementing its features.

[Product Requirements](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874067) · [SwiftUI Prototyping](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47906817) · [Framework7 v9 standard](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47972369)
