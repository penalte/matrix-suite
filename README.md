# PENALTE Matrix Stack

[![Container images](https://github.com/penalte/matrix-stack/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/penalte/matrix-stack/actions/workflows/image.yml)
[![License: AGPL-3.0-only](https://img.shields.io/badge/license-AGPL--3.0--only-blue)](LICENSE)

Self-hosted Matrix chat and calls in two Docker images.

- **matrix-suite** is the homeserver: Synapse, Matrix Authentication Service (MAS), Element Web, Element Admin and PostgreSQL in one container.
- **matrix-rtc** handles calls: LiveKit for audio and video, and lk-jwt-service to issue call tokens.

Run both on one machine, or put matrix-rtc on a small VPS so the network behind your homeserver never needs open media ports.

> **Early development.** Evaluate with a fresh data directory. This project packages upstream components independently of Element's official Element Server Suite.

## Architecture

```mermaid
flowchart LR
    clients["Element Web<br/>Element X"]
    subgraph home["Homeserver host"]
        proxy1["HTTPS proxy<br/>chat.example.org"] --> suite["matrix-suite<br/>Synapse · MAS · Element · PostgreSQL"]
    end
    subgraph vps["Call host"]
        proxy2["HTTPS proxy<br/>rtc.example.org"] --> rtc["matrix-rtc<br/>LiveKit · lk-jwt-service"]
    end
    clients -- "chat and sign-in" --> proxy1
    clients -- "call signaling" --> proxy2
    clients -- "audio and video<br/>30001/tcp · 30002/udp" --> rtc
    suite -- "call token requests" --> proxy2
    rtc -- "membership checks" --> proxy1
```

- Chat, sign-in and administration stay on the homeserver host.
- Phones and browsers send call media straight to matrix-rtc, so only the call host needs open media ports.
- Synapse forwards call-token requests to matrix-rtc with a shared application-service token, and matrix-rtc checks room membership with Synapse.
- If matrix-rtc is down, calls fail and chat keeps working. Each image's health check covers only its own services.

## Images

| Image | Contains | Ports |
|---|---|---|
| `ghcr.io/penalte/matrix-suite` | Synapse, MAS, Element Web, Element Admin, PostgreSQL | `8080/tcp` for the reverse proxy |
| `ghcr.io/penalte/matrix-rtc` | LiveKit, lk-jwt-service | `8080/tcp` for the reverse proxy, `30001/tcp` and `30002/udp` for media |

Both images are released together under one version. Always run the same tag on both.

- `X.Y.Z` tags, such as `0.2.4`, are releases and never change.
- `latest` is the newest release. It moves with each release, so update both images together and read [Upgrading](docs/upgrading.md) first.
- `edge` is the most recent published build of `main`. Each published build is also tagged with its commit SHA.
- The images are built for `linux/amd64`.

## Scope

The stack targets personal, family and small-community servers that one administrator runs.

- One matrix-suite container serves one homeserver with its own PostgreSQL. It does not run Synapse workers or scale across hosts.
- One matrix-rtc container serves the calls of one homeserver.
- Configuration comes from a few environment variables, with optional YAML overrides for anything else ([Configuration](docs/configuration.md)).

For larger or supported deployments, use Element's official Element Server Suite.

## Quick start

You need two DNS names, such as `chat.example.org` for the homeserver and `rtc.example.org` for calls, and an HTTPS reverse proxy in front of each container.

1. **Start the homeserver.** On the homeserver host:

   ```sh
   cd deploy/matrix-suite
   cp .env.example .env    # set MATRIX_SERVER_NAME, MATRIX_PUBLIC_URL and MATRIX_RTC_URL
   docker compose up -d
   ```

2. **Share the call tokens.** The first start creates `data/secrets/rtc-as` and `data/secrets/rtc-hs`. Copy both files to `data/secrets/` on the call host.

3. **Start the call service.** On the call host:

   ```sh
   cd deploy/matrix-rtc
   cp .env.example .env    # use the same three addresses
   docker compose up -d
   ```

4. **Publish them.** Point each hostname's reverse proxy at its container's HTTP port with WebSockets enabled, and open `30001/tcp` and `30002/udp` on the call host.

The [deployment guide](docs/deployment.md) walks through each step, including reverse proxy examples, firewall rules, coturn and verification. On Unraid, use the [Docker Manager templates](docs/unraid.md).

## Documentation

| Guide | Covers |
|---|---|
| [Deployment](docs/deployment.md) | DNS, reverse proxies, firewall, sharing tokens, one-host setups, verification and the security model |
| [Configuration](docs/configuration.md) | Every environment variable, editable overrides, secrets, previews and Element Web customization |
| [Unraid](docs/unraid.md) | Installing both templates in Docker Manager |
| [Upgrading](docs/upgrading.md) | Steps between releases, including from 0.1.0, where calls ran inside matrix-suite |
| [Development](docs/development.md) | Building, testing and releasing the images |
| [Contributing](CONTRIBUTING.md) | Reporting problems and proposing changes |
| [Security policy](SECURITY.md) | Reporting vulnerabilities |
| [Changelog](CHANGELOG.md) | Changes in each release |

## Components

| Component | Version | Image | Role |
|---|---|---|---|
| [Synapse](https://github.com/element-hq/synapse) | 1.167.0 | matrix-suite | Matrix homeserver |
| [Matrix Authentication Service](https://github.com/penalte/matrix-authentication-service/tree/1.31.0-penalte.1) | 1.31.0-penalte.1 | matrix-suite | Sign-in with optional [fresh upstream authentication](docs/configuration.md#pocket-id-and-other-openid-connect-providers) |
| [Element Web](https://github.com/element-hq/element-web) | 1.12.36 | matrix-suite | Browser client at `/` |
| [Element Admin](https://github.com/element-hq/element-admin) | 0.1.21 | matrix-suite | Administration at `/admin/` |
| [PostgreSQL](https://www.postgresql.org/) | 17 | matrix-suite | Separate Synapse and MAS databases |
| [LiveKit](https://github.com/livekit/livekit) | 1.14.0 | matrix-rtc | Call media and signaling |
| [lk-jwt-service](https://github.com/element-hq/lk-jwt-service) | 0.11.0 | matrix-rtc | Call tokens for the homeserver's users, with a small [routing patch](images/matrix-rtc/build/patch-lk-jwt-service.py) |

Versions follow the [ESS Community 26.12.2 component set](https://github.com/element-hq/ess-helm/blob/26.12.2/charts/matrix-stack/values.yaml). Element Admin is built with a subpath patch for its assets, router and OAuth callback.

## License

Project files are available under [AGPL-3.0-only](LICENSE). Upstream components keep their own licenses.
