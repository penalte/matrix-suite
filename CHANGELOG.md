# Changelog

All notable changes to this project are documented here. Both images share one version number. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- Optional fresh upstream sign-in for OAuth and compatibility SSO approvals through [PENALTE MAS](https://github.com/penalte/matrix-authentication-service). Set `MATRIX_OIDC_FORCE_REAUTH=true` to enable it.
- Configure signed provider logout notifications with `MATRIX_OIDC_BACKCHANNEL_LOGOUT`. Both changes preserve the default sign-in behavior. See [OIDC configuration](docs/configuration.md#pocket-id-and-other-openid-connect-providers).

## 0.2.4 - 2026-12-12

### Fixed

- Check persistent keys and database files on restart, restrict private previews and redact Redis credentials. See [upgrade instructions](docs/upgrading.md) for nginx overrides and token rotation.
- Verify both releases before promoting tags and support retrying partial publication with matching images.
- Check every service environment for inherited OIDC secrets during smoke tests.

### Added

- `docs/examples/` has an example of every override file in `config/`, for Synapse, MAS, Element Web, Element Admin, Synapse's registration of matrix-rtc, PostgreSQL, LiveKit and lk-jwt-service. Each lists every setting you can change, commented out, with defaults and notes. `docs/examples/generate.py` writes the Synapse, MAS and PostgreSQL examples from each project's own list of settings, and checks the others against theirs.
- Each release is also tagged `latest`. The **Move latest** workflow points it at an existing release, such as an earlier one to roll back to.

## 0.2.3 - 2026-12-11

Single sign-on creates accounts without a confirmation screen, and `mas.yaml` can change the provider by its id. The Unraid templates carry their saved-template names. [Upgrading](docs/upgrading.md#022-to-023) needs no changes to your settings.

### Changed

- The first single sign-on creates the Matrix account without MAS's confirmation screen, with the display name and email address from the provider. `mas.yaml` can bring the screen back; see [Changing how sign-in works](docs/configuration.md#changing-how-sign-in-works).
- In override files, a list whose default items have an `id`, such as MAS's `upstream_oauth2.providers`, merges item by item, so `mas.yaml` can change the generated provider without repeating its client secret. Other lists still replace the default.
- matrix-suite refuses a `mas.yaml` that turns off password sign-in when no single sign-on provider is set.
- The Unraid templates are now `templates/my-matrix-suite.xml` and `templates/my-matrix-rtc.xml`, the names Docker Manager gives a container's saved settings, so they can be copied without renaming. Their template URLs changed to match.
- The Unraid guide warns that a second copy of a template with the same container name makes **Edit** open its blank fields, which **Apply** then saves over the container's settings.

## 0.2.2 - 2026-12-11

Single sign-on can take its client secret from the Unraid template. [Upgrading](docs/upgrading.md#021-to-022) needs no changes to your settings.

### Added

- Icons for the Unraid templates: a chat bubble for matrix-suite and a video camera for matrix-rtc.
- `MATRIX_OIDC_CLIENT_SECRET`, a masked **OIDC client secret** field in the Unraid template, so single sign-on needs no file in the root-only secrets folder. `/data/secrets/oidc` still works.

### Changed

- The images on GHCR are public, so pulling them no longer needs a GitHub sign-in.

## 0.2.1 - 2026-12-11

A branding folder for Element Web and cleaner startup logs. [Upgrading](docs/upgrading.md#020-to-021) needs no changes to your settings.

### Added

- OCI labels with each image's release version, commit and documentation link.
- Each release publishes a GitHub release with its changelog section.
- Contributing guide, issue forms, pull request template and Dependabot updates for base images and GitHub Actions.
- A `branding/` folder in matrix-suite's data directory, served at `/branding/`. Element Web picks up a logo, background, welcome page and home page placed there, with no configuration.
- Guide to customizing Element Web from the data directory.

### Changed

- Synapse uses a generated macaroon secret in `/data/secrets/synapse-macaroon` and an explicit trusted key server, so it starts without configuration warnings. User sessions are unaffected, because MAS issues them.
- supervisord no longer logs a critical warning on every start.

### Removed

- Migration of previews and native overrides from development builds that predate 0.1.0. Such installations should upgrade through 0.2.0.

## 0.2.0 - 2026-12-11

Calls now run in a separate image. Read [Upgrading](docs/upgrading.md#010-to-020) before updating.

### Added

- `matrix-rtc` image with LiveKit and lk-jwt-service, to run calls on a separate host such as a VPS, or next to matrix-suite.
- `MATRIX_RTC_URL` and `MATRIX_RTC_INTERNAL_URL` on matrix-suite, to point Synapse and clients at matrix-rtc.
- Unraid template, Compose file and `.env` example for matrix-rtc.
- Deployment guide with DNS, reverse proxy, firewall and TURN setup, and the security model of the call tokens.
- Template validation in CI, and a smoke test that runs both images together, including an outage of matrix-rtc.

### Changed

- Synapse forwards call-token requests to matrix-rtc, authenticated with the existing `rtc-hs` token.
- matrix-suite exposes only its HTTP port. Its health check no longer depends on calls.
- Calls are optional. Without `MATRIX_RTC_URL`, matrix-suite advertises no call service.
- The call service's application-service namespace covers only the homeserver's own users.
- Compose files moved to `deploy/matrix-suite/` and `deploy/matrix-rtc/`, and run the published release by default.
- Sources moved to `images/shared/`, `images/matrix-suite/` and `images/matrix-rtc/`.
- The repository is now `penalte/matrix-stack`, renamed from `penalte/matrix-suite`. Image names are unchanged.
- Unraid templates follow Docker Manager's conventions for shown and advanced settings.
- The publish workflow releases both images under one version, and checks that neither version exists before pushing either.

### Removed

- LiveKit, lk-jwt-service and the `30001/tcp` and `30002/udp` media ports from matrix-suite.
- `MATRIX_RTC_NODE_IP` from matrix-suite. Set it on matrix-rtc.

## 0.1.0 - 2026-12-10

First release: Synapse, Matrix Authentication Service, Element Web, Element Admin, LiveKit, lk-jwt-service and PostgreSQL in one image, with a Compose file and an Unraid template.
