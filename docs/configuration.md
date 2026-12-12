# Configuration

Both images take their deployment settings from environment variables and keep everything else under `/data`. This page lists the variables, the editable files and the secrets for each image.

## Environment variables

### matrix-suite

| Variable | Required | Description |
|---|---|---|
| `MATRIX_SERVER_NAME` | Yes | Domain in Matrix IDs, such as `chat.example.org` for `@alice:chat.example.org`. Fixed after the first start. |
| `MATRIX_PUBLIC_URL` | Yes | HTTPS origin that the reverse proxy serves, such as `https://chat.example.org`. No path. |
| `MATRIX_RTC_URL` | No | HTTPS origin of matrix-rtc, such as `https://rtc.example.org`. It must use a different hostname or port from `MATRIX_PUBLIC_URL`. Leave empty to run without calls. |
| `MATRIX_RTC_INTERNAL_URL` | No | Direct address Synapse uses for matrix-rtc, such as `http://matrix-rtc:8080` on a shared Docker network. Defaults to `MATRIX_RTC_URL`. |
| `MATRIX_PROXY_CIDR` | No | Address or network of the reverse proxy, trusted for the client address in `X-Forwarded-For`. See [Reverse proxy address](#reverse-proxy-address). |
| `PUID`, `PGID` | No | Owner and group of the editable files in `/data/config`. Set both or neither. |
| `MATRIX_TURN_HOST` | No | coturn host for Element's legacy one-to-one calls. Needs `/data/secrets/turn`. |
| `MATRIX_TURN_UDP_PORT`, `MATRIX_TURN_TLS_PORT` | With TURN | coturn's UDP and TLS ports. Set at least one. |
| `MATRIX_OIDC_ISSUER` | No | Exact issuer URL of Pocket ID or another OpenID Connect provider. |
| `MATRIX_OIDC_CLIENT_ID` | With OIDC | Client ID at the provider. |
| `MATRIX_OIDC_CLIENT_SECRET` | With OIDC, unless `/data/secrets/oidc` exists | Client secret at the provider. Takes precedence over `/data/secrets/oidc`. Only MAS receives it: the services do not inherit the variable. |
| `MATRIX_OIDC_NAME` | No | Name on the sign-in button. Defaults to `Pocket ID`. |
| `MATRIX_OIDC_FORCE_REAUTH` | No | Set to `true` to require a fresh upstream transaction for each OAuth or compatibility SSO approval. Defaults to `false`. Requires the PENALTE MAS build. |
| `MATRIX_OIDC_BACKCHANNEL_LOGOUT` | No | How MAS handles signed provider logout notifications. Choose `do_nothing` (default), `logout_browser_only`, or `logout_all`. |
| `PGCTLTIMEOUT` | No | Seconds PostgreSQL may take to finish crash recovery at startup. Defaults to `600`. |

### matrix-rtc

| Variable | Required | Description |
|---|---|---|
| `MATRIX_SERVER_NAME` | Yes | The homeserver's server name, exactly as on matrix-suite. |
| `MATRIX_PUBLIC_URL` | Yes | The homeserver's public HTTPS origin. |
| `MATRIX_RTC_URL` | Yes | HTTPS origin that the reverse proxy serves for this container. Must match matrix-suite's value. |
| `MATRIX_INTERNAL_URL` | No | Direct address for the homeserver, such as `http://matrix-suite:8080` on a shared Docker network. Defaults to `MATRIX_PUBLIC_URL`. |
| `MATRIX_RTC_NODE_IP` | No | Public IP address that call clients connect to. LiveKit discovers it automatically when empty. |
| `PUID`, `PGID` | No | Owner and group of the editable files in `/data/config`. Set both or neither. |
| `MATRIX_TURN_HOST` | No | coturn host that LiveKit offers to clients behind strict firewalls. Needs `/data/secrets/turn`. |
| `MATRIX_TURN_UDP_PORT`, `MATRIX_TURN_TLS_PORT` | With TURN | coturn's UDP and TLS ports. Set at least one. |

For local testing, both images accept `http://localhost` origins.

## The data directory

| Path under `/data` | Contents | Who edits it |
|---|---|---|
| `config/` | YAML overrides merged over the image defaults | You |
| `branding/` | matrix-suite only. Logos, images and pages for Element Web, served at `/branding/` | You |
| `config-admin/` | Native nginx and supervisord overrides, root only | Administrators |
| `config-effective/` | Redacted previews of the generated configuration, refreshed on each start | Read only |
| `secrets/` | Generated and supplied secrets, root only | Rarely, as root |

matrix-suite also keeps PostgreSQL, Synapse's media and signing key, and the initialized server name under `/data`.

## Editable overrides

Each image creates its override files on first start. Edit one with just the settings you want to change, then restart the container.

Each file's example in [`examples/`](examples/) lists every setting you can change in it, with defaults, notes and a link to the upstream reference. Every setting is commented out, so you can copy an example over the file in `config/` as it is, then uncomment the settings you want. The top of each example lists what it leaves out, such as settings the image sets itself, and why.

| File in `config/` | Image | Applies to | Every setting |
|---|---|---|---|
| `synapse.yaml` | matrix-suite | Synapse | [example](examples/synapse.yaml) |
| `mas.yaml` | matrix-suite | Matrix Authentication Service | [example](examples/mas.yaml) |
| `rtc-registration.yaml` | matrix-suite | Synapse's registration of matrix-rtc, created when `MATRIX_RTC_URL` is set | [example](examples/rtc-registration.yaml) |
| `element-web.yaml` | matrix-suite | Element Web's public `config.json` | [example](examples/element-web.yaml) |
| `element-admin.yaml` | matrix-suite | Element Admin's public settings | [example](examples/element-admin.yaml) |
| `postgresql.conf` | matrix-suite | PostgreSQL, included by its native configuration | [example](examples/postgresql.conf) |
| `livekit.yaml` | matrix-rtc | LiveKit | [example](examples/livekit.yaml) |
| `rtc-auth.yaml` | matrix-rtc | lk-jwt-service environment variables, as string values | [example](examples/rtc-auth.yaml) |

Nested mappings merge recursively. Lists replace the default as a whole, except lists whose default items have an `id`, such as MAS's `upstream_oauth2.providers`: an item with the same `id` merges into the default item, and any other item is added. For example, to make Element Web default to the dark theme, put this in `element-web.yaml`:

```yaml
default_theme: dark
```

The images rely on their documented loopback addresses and reserve the initialized server name. If you change a listener or a backend path, change every service that depends on it.

Keep the application-service tokens in `secrets/rtc-as` and `secrets/rtc-hs`. matrix-suite refuses an `rtc-registration.yaml` that overrides them, because matrix-rtc reads the same files.

### Native overrides

For nginx and supervisord, put a file in `config-admin/`. Make it root-owned with mode `0644` or stricter, starting from the matching preview in `config-effective/` except for `nginx.conf`.

- `nginx-extra.conf` adds directives to the server block, such as `client_max_body_size` or `proxy_read_timeout`.
- For a full nginx replacement, copy `config-effective/nginx.conf.template` to `config-admin/nginx.conf`. Keep the active `@SCHEME@` placeholders and, on matrix-suite, `@TRUST@`. The rendered preview already contains resolved addresses and cannot track future environment changes.
- `supervisord.conf` replaces the bundled file.

### Previews

On each start, both images write the generated configuration to `config-effective/`. Private YAML previews require root access (0600). Known credential fields and database URLs are masked. Use `!secret` for custom settings and review files before sharing them.

## Secrets

`/data/secrets/` is owned by root with mode `0700`. Create any file you supply as root with mode `0600`.

| File | Image | Source |
|---|---|---|
| `synapse-db`, `synapse-macaroon`, `mas-db`, `synapse-mas`, `mas-encryption`, `mas-rsa.pem` | matrix-suite | Generated on first start |
| `rtc-as`, `rtc-hs` | matrix-suite | Generated on the first start with `MATRIX_RTC_URL` set |
| `rtc-as`, `rtc-hs` | matrix-rtc | Copied from matrix-suite. See [Deployment](deployment.md#3-copy-the-call-tokens) |
| `livekit-api` | matrix-rtc | Generated on first start |
| `turn` | Either | You supply coturn's shared secret |
| `oidc` | matrix-suite | You supply the OIDC client secret, unless you set `MATRIX_OIDC_CLIENT_SECRET` |

### Secrets in overrides

To use a private value in a YAML override, put it in `/data/secrets/overrides/<file>/`, where `<file>` is the override's name without `.yaml`. Then refer to it with `!secret`. For example, store Synapse's SMTP password in `/data/secrets/overrides/synapse/smtp-pass` and add to `config/synapse.yaml`:

```yaml
email:
  smtp_pass: !secret smtp-pass
```

The preview shows a redacted reference. `element-web.yaml` and `element-admin.yaml` cannot use secrets, because browsers download those settings.

## File ownership

`PUID` and `PGID` set the owner of `config/`, `branding/` and the editable files in `config/`, with group-writable modes. Unraid uses `99` and `100`. They change file ownership only: each service still runs under its own account, and databases, media, keys, secrets and `config-admin/` keep their own owners. Avoid recursive permission changes on the data directory.

## Sign-in

### Local accounts

Public registration is off. Create accounts with MAS, adding `--admin` for an administrator:

```sh
docker exec -it matrix-suite mas-cli manage register-user --config /run/matrix-suite/mas.json
```

### Pocket ID and other OpenID Connect providers

1. In the provider, create a confidential client with the callback `https://chat.example.org/auth/upstream/callback/01KF5QNHKZBS6DVJN4WQMX68AG`, using your public URL. It needs the `openid`, `profile` and `email` scopes.
2. Set `MATRIX_OIDC_ISSUER` to the provider's exact issuer URL, and `MATRIX_OIDC_CLIENT_ID` and `MATRIX_OIDC_CLIENT_SECRET` to the client's ID and secret. Then restart.

For shared computers, enable mandatory reauthentication on the Pocket ID
client and set `MATRIX_OIDC_FORCE_REAUTH=true`. MAS requests `prompt=login`.
Pocket ID controls whether it asks for a passkey. This policy covers OAuth
consent and compatibility SSO. It leaves device codes, direct password login
and existing sessions unchanged. Use a single upstream provider and disable
password login if you need provider-only access. A second login in another
tab supersedes the first. Complete approval within ten minutes.

To end matching MAS browser sessions when Pocket ID signs out, configure
`https://chat.example.org/auth/upstream/backchannel-logout/01KF5QNHKZBS6DVJN4WQMX68AG`
as the client's back-channel logout URL, substituting your public host.
Set `MATRIX_OIDC_BACKCHANNEL_LOGOUT=logout_browser_only`. The `logout_all`
policy also ends associated client sessions. Test an actual sign-out and
confirm the MAS log reports a matching browser session before relying on it.

The variable is the simplest way to supply the secret, but Docker keeps it in the container's settings, and Unraid in the saved template on the flash drive. To keep it only in the data directory, leave `MATRIX_OIDC_CLIENT_SECRET` empty and put the secret in `/data/secrets/oidc` as root.

The first sign-in through the provider creates the Matrix account without a confirmation screen. The username is the provider's `preferred_username`, and the display name and email address come from its `name` and `email`.

### Changing how sign-in works

Change sign-in in `mas.yaml`; [`config-effective/mas.yaml`](#previews) shows the current settings. To show only the provider's button, without the username and password form:

```yaml
passwords:
  enabled: false
```

Then the provider is the only way in: accounts that have only a password can no longer sign in, and nobody can sign in while the provider is down. matrix-suite refuses this setting when no provider is set.

To change the provider's settings, name it by its `id` and give only what changes. For example, to show the confirmation screen again and let people pick their own username:

```yaml
upstream_oauth2:
  providers:
    - id: 01KF5QNHKZBS6DVJN4WQMX68AG
      claims_imports:
        skip_confirmation: false
        localpart:
          action: suggest
```

The other import actions are `ignore`, `force` and `require`; see MAS's [claims imports](https://element-hq.github.io/matrix-authentication-service/reference/configuration.html#upstream_oauth2). Skipping the screen needs `localpart` set to `require` and no `suggest` action.

## Customizing Element Web

Element Web reads its settings from `/config.json`, which matrix-suite generates from `config/element-web.yaml`. Your customizations live in the data directory, not in the image, so they carry over to new releases.

1. Add the [Element Web options](https://github.com/element-hq/element-web/blob/v1.12.36/docs/config.md) you want to `config/element-web.yaml`.
2. Restart the container.
3. Check the result at `https://chat.example.org/config.json`, or in `config-effective/element-web.yaml`.

matrix-suite sets `default_server_config`, `disable_custom_urls` and `disable_guests`, so Element always uses this homeserver and offers no guest access. Keep them. Every browser downloads these settings, so never put private values in this file.

| To change | Options |
|---|---|
| Name and theme | `brand`, `default_theme`, and colors and fonts with [`setting_defaults.custom_themes`](https://github.com/element-hq/element-web/blob/v1.12.36/docs/theming.md#custom-themes) |
| Sign-in pages | A logo and background in [`branding/`](#your-own-logo-images-and-pages), `branding.auth_footer_links`, `embedded_pages.login_for_welcome` |
| Welcome and home pages | `welcome.html` and `home.html` in [`branding/`](#your-own-logo-images-and-pages), or `embedded_pages.welcome_url` and `embedded_pages.home_url` |
| Sign-in flow | `sso_redirect_options`, such as `immediate: true` to open the sign-in page directly, and `logout_redirect_url` |
| Visible features | `UIFeature.*` flags under `setting_defaults`, such as `UIFeature.feedback` or `UIFeature.locationSharing`, and labs flags under `features` |
| User defaults | Other settings under `setting_defaults`, such as `MessageComposerInput.showPollsButton` |
| Calls | `element_call.use_exclusively: true` keeps only Element Call, which uses matrix-rtc, and removes the Jitsi option |
| Integration manager | `integrations_ui_url`, `integrations_rest_url` and `integrations_widgets_urls` set to `null` turn off Element's hosted integration manager |
| Policies and help | `terms_and_conditions_links`, `report_event.admin_message_md`, `help_url`, `user_notice` |

For example:

```yaml
brand: Example Chat
default_theme: dark
branding:
  auth_footer_links:
    - text: Code of conduct
      url: https://example.org/conduct
element_call:
  use_exclusively: true
integrations_ui_url: null
integrations_rest_url: null
integrations_widgets_urls: null
setting_defaults:
  UIFeature.feedback: false
```

### Your own logo, images and pages

matrix-suite creates a `branding/` folder in the data directory and serves everything in it at `https://chat.example.org/branding/`. Copy your files there; on Unraid, that is `appdata/matrix-suite/branding/` on the appdata share.

Element Web uses these file names automatically after a restart:

| File | Used as |
|---|---|
| `logo.svg`, `logo.png` or `logo.webp` | Logo on the sign-in pages |
| `background.jpg`, `background.jpeg`, `background.png` or `background.webp` | Background of the sign-in pages |
| `welcome.html` | Welcome page, instead of Element's own |
| `home.html` | Home page inside the app ([guide](https://github.com/element-hq/element-web/blob/v1.12.36/docs/custom-home.md)) |

Refer to any other file as `/branding/<file>`, for example in `branding.auth_footer_links` or `custom_translations_url`. Settings in `element-web.yaml` take precedence over the automatic ones, and `embedded_pages.login_for_welcome: true` replaces any welcome page with the sign-in form.

Everything in `branding/` is public. Files must be readable by all users, and symbolic links are not served.

The browser tab icon, the image shown in link previews and Element's built-in text come from Element's build. Configuration cannot change them, except text through `custom_translations_url`.

## Reverse proxy address

Behind a reverse proxy, matrix-suite sees the proxy's address unless `MATRIX_PROXY_CIDR` trusts it. Without it, per-IP rate limits treat all clients as one.

To find the address the container actually sees:

1. Add `access_log /dev/stdout proxy_peer;` to `config-admin/nginx-extra.conf` and restart.
2. Make a request through the proxy. The first address before the arrow in `docker logs matrix-suite` is the peer.
3. Set `MATRIX_PROXY_CIDR` to that address, such as `172.18.0.5` or `172.18.0.5/32`, and remove the log line.

Trust only a proxy that sets the real client address. If Docker reports its bridge gateway as the peer, keep the HTTP port reachable only from the proxy.

## Server name and discovery

If `MATRIX_SERVER_NAME` differs from the hostname in `MATRIX_PUBLIC_URL`, also serve discovery on the server-name host:

- `/.well-known/matrix/client` with `m.homeserver.base_url` set to the public URL, CORS allowed, and, if you use calls, the `org.matrix.msc4143.rtc_foci` entry from matrix-suite's own copy.
- `/.well-known/matrix/server` with `m.server` set to the public hostname and port, such as `chat.example.org:443`.

[Client discovery](https://spec.matrix.org/latest/client-server-api/#getwell-knownmatrixclient) · [Server discovery](https://spec.matrix.org/latest/server-server-api/#resolving-server-names)
