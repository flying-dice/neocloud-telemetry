# NeoCloud application template

Use this GitHub template to create an independent NeoCloud app. The starter exposes a small HTTP endpoint so you can verify packaging, release, and installation before writing product code.

## Initialise and develop

1. Select **Use this template** in GitHub and clone the generated repository.
2. Set `app`, `name`, and `description` in `app/neocloud.json`. The manifest supplies the archive prefix and catalog metadata. Declare only the platform modules and resource URI permissions that the application needs.
3. Replace the [starter requirements](requirements/index.md) with the app's vault. For a UI app, finish the reviewed SwiftUI prototype and target-device verification before building the web UI. [Product Requirements and UX Design](https://flying-dice.atlassian.net/wiki/spaces/NEOC/pages/47874049)
4. Put the Luau entry at `app/main.luau`, or point `entry` to its location. Place web assets under `app/public/` when the app needs them.

Run the packager tests and build an archive locally with Python 3.9 or newer.

```sh
python3 -m unittest discover -s tests
python3 scripts/package_release.py v0.0.0-dev dist
```

Use `neocloud deploy app --url "$NEOCLOUD_URL" --grant-declared` against a scratch node where you can grant the declared modules. Query `GET /apps/<app>/api/health` to check the starter. [NeoCloud manual](https://github.com/flying-dice/neoc/blob/main/crates/neocloud/README.md#the-catalog-apps-from-release-archives)

## Release and install

Push a new `vX.Y.Z` tag. GitHub Actions runs the checks and publishes `<app>-X.Y.Z.tar.gz` using its repository token. A tag such as `v0.1.0-rc.1` publishes a prerelease.

In NeoCloud, choose **Projects → Add from releases**, select **GitHub**, enter your repository and set the asset pattern to `<app>-*.tar.gz`. NeoCloud can read public repositories anonymously within GitHub’s rate limit. A token with read access to repository contents raises that limit. For a private repository, give NeoCloud a token with read access to its contents. Accept the app's declared modules on first install.
