"""Generate Matrix Suite's runtime configuration from the environment and /data.

The entrypoint runs this as root before supervisord starts. It validates the
deployment settings, creates first-start secrets, merges the editable overrides
in /data/config and writes each service's configuration to /run/matrix-suite.
"""

import base64
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

import yaml

from environment import origin, proxy_trust, require_separate_hosts, server_name, turn_server, warn
from settings import (
    CONFIG, apply_config_owner, editable_directory, prepare_config, prepare_secrets,
    remove_previews, render_native, require_persisted, resolve, secret, seed, write,
)


RUNTIME = Path("/run/matrix-suite")
IDENTITY = Path("/data/server-name")
# Files the operator adds for Element Web. nginx serves them at /branding/.
BRANDING = Path("/data/branding")
BRANDING_FILES = (
    (("branding", "auth_header_logo_url"), ("logo.svg", "logo.png", "logo.webp")),
    (("branding", "welcome_background_url"), ("background.jpg", "background.jpeg", "background.png", "background.webp")),
    (("embedded_pages", "welcome_url"), ("welcome.html",)),
    (("embedded_pages", "home_url"), ("home.html",)),
)
PROVIDER_ID = "01KF5QNHKZBS6DVJN4WQMX68AG"
RTC_PROXY_PREFIX = "rtc/livekit"
# Matrix Suite 0.1.0 also ran LiveKit and lk-jwt-service. Their settings now belong to matrix-rtc.
RETIRED_OVERRIDES = ("livekit.yaml", "rtc-auth.yaml")
RETIRED_VARIABLES = ("MATRIX_RTC_NODE_IP",)


def runtime_config(name, content, user="root", mode=0o600):
    write(RUNTIME / name, json.dumps(content, indent=2) + "\n", user, mode)


def listener(name, port, resources, prefix=None):
    value = {
        "name": name,
        "binds": [{"host": "127.0.0.1", "port": port}],
        "resources": [
            {"name": resource} if isinstance(resource, str) else resource
            for resource in resources
        ],
    }
    if prefix:
        value["prefix"] = prefix
    return value


def check_identity(name):
    if IDENTITY.exists() and IDENTITY.read_text().strip() != name:
        raise SystemExit("MATRIX_SERVER_NAME differs from the name initialized in /data")

    data = IDENTITY.parent
    postgres = data / "postgres"
    synapse = data / "synapse"
    keys = data / "secrets"
    marker = data / ".suite-initialized"
    # Also recognize releases predating the marker. Empty service directories
    # are created by the entrypoint even when configuration validation fails.
    if marker.exists() or IDENTITY.exists() or any(
        path.exists() and any(path.iterdir()) for path in (postgres, synapse)
    ):
        require_persisted(IDENTITY, postgres / "PG_VERSION", postgres / "global/pg_control",
                          synapse / "signing.key", *(keys / key for key in (
                              "mas-encryption", "mas-rsa.pem", "synapse-mas", "synapse-macaroon",
                              "synapse-db", "mas-db")))
    tokens = [keys / "rtc-as", keys / "rtc-hs"]
    if (data / ".rtc-registered").exists() or any(path.exists() for path in tokens):
        require_persisted(*tokens)



def branding_defaults():
    """Point Element Web at the well-known files in /data/branding, such as logo.svg.

    element-web.yaml can still override each of these settings.
    """
    editable_directory(BRANDING)
    defaults = {}
    for (section, key), names in BRANDING_FILES:
        found = next((name for name in names
                      if (BRANDING / name).is_file() and not (BRANDING / name).is_symlink()), None)
        if found:
            defaults.setdefault(section, {})[key] = f"/branding/{found}"
    return defaults


def oidc_client_secret():
    """Return the OIDC client secret from MATRIX_OIDC_CLIENT_SECRET, or else /data/secrets/oidc.

    The entrypoint removes the variable before the services start, so only MAS
    receives the secret, through its configuration.
    """
    if value := os.getenv("MATRIX_OIDC_CLIENT_SECRET", "").strip():
        return value
    return secret("oidc", missing=(
        "Set MATRIX_OIDC_CLIENT_SECRET to the OIDC client secret, or put it in /data/secrets/oidc"
    ))


def report_retired_settings():
    for variable in RETIRED_VARIABLES:
        if os.getenv(variable):
            warn(f"{variable} is ignored. Set it on matrix-rtc, which now runs LiveKit.")
    for name in RETIRED_OVERRIDES:
        if (CONFIG / name).exists():
            warn(f"{CONFIG / name} is no longer used. Move its settings to /data/config/{name} on matrix-rtc.")
    remove_previews(*RETIRED_OVERRIDES)


def database_bootstrap(passwords):
    sql = []
    for role, password in passwords.items():
        if not re.fullmatch(r"[a-f0-9]{64}", password):
            raise SystemExit("Generated database credentials have an invalid format")
        sql.extend([
            f"SELECT 'CREATE ROLE {role} LOGIN' WHERE NOT EXISTS "
            f"(SELECT FROM pg_roles WHERE rolname = '{role}') \\gexec",
            f"ALTER ROLE {role} PASSWORD '{password}';",
            f"SELECT 'CREATE DATABASE {role} OWNER {role} TEMPLATE template0 "
            f"ENCODING ''UTF8'' LC_COLLATE ''C'' LC_CTYPE ''C''' WHERE NOT EXISTS "
            f"(SELECT FROM pg_database WHERE datname = '{role}') \\gexec",
        ])
    write(RUNTIME / "bootstrap.sql", "\n".join(sql) + "\n")


def register_rtc_authorizer(name, target):
    """Register matrix-rtc's lk-jwt-service as a Synapse application service.

    Synapse forwards clients' /rtc/livekit/ requests to the target with the
    hs_token (MSC4512). The service checks room membership with the as_token
    (MSC4502) and acts for local users when it schedules their call-leave
    events, so its user namespace covers this server's users only.
    """
    tokens = {
        "as_token": secret("rtc-as", secrets.token_hex),
        "hs_token": secret("rtc-hs", secrets.token_hex),
    }
    registration = resolve("rtc-registration.yaml", {
        "id": "lk-jwt-service",
        **tokens,
        "sender_localpart": "_lk_jwt_service",
        "namespaces": {"users": [{"exclusive": False, "regex": f"@.*:{re.escape(name)}"}]},
        "url": None,
        "io.element.msc4502.scopes": ["urn:matrix:client:io.element.msc4502:rooms:is_joined"],
        "io.element.msc4512.proxy_prefix": RTC_PROXY_PREFIX,
        "io.element.msc4512.proxy_url": target.url,
    })
    if any(registration.get(key) != value for key, value in tokens.items()):
        raise SystemExit(
            "Keep the RTC tokens in /data/secrets/rtc-as and /data/secrets/rtc-hs, which matrix-rtc "
            "also reads, instead of overriding them in rtc-registration.yaml"
        )
    runtime_config("rtc-registration.json", registration, "matrix-synapse")


def main():
    name = server_name()
    public = origin("MATRIX_PUBLIC_URL")
    rtc = origin("MATRIX_RTC_URL", required=False)
    rtc_internal = origin("MATRIX_RTC_INTERNAL_URL", required=False, internal=True)
    if rtc:
        require_separate_hosts(public, rtc)
    elif rtc_internal:
        raise SystemExit("Set MATRIX_RTC_URL together with MATRIX_RTC_INTERNAL_URL")
    trust = proxy_trust()
    turn = turn_server()
    if name != public.hostname:
        print(f"Publish Matrix discovery on the server-name host {name}. See the reverse proxy guide.",
              file=sys.stderr)

    check_identity(name)
    prepare_secrets()
    config_owner = prepare_config()
    report_retired_settings()
    seed("postgresql.conf", "# PostgreSQL overrides. Database access is local to the container.\n")

    synapse_password = secret("synapse-db", secrets.token_hex)
    mas_password = secret("mas-db", secrets.token_hex)
    shared = secret("synapse-mas", secrets.token_hex)
    database_bootstrap({"synapse": synapse_password, "mas": mas_password})

    synapse = {
        "server_name": name,
        "public_baseurl": public.url + "/",
        "report_stats": False,
        "signing_key_path": "/data/synapse/signing.key",
        "macaroon_secret_key": secret("synapse-macaroon", secrets.token_hex),
        # Synapse's own default, set explicitly so it does not warn on every start.
        "trusted_key_servers": [{"server_name": "matrix.org"}],
        "suppress_key_server_warning": True,
        "media_store_path": "/data/synapse/media",
        "listeners": [{"port": 8008, "bind_addresses": ["127.0.0.1"], "type": "http",
                       "tls": False, "x_forwarded": True,
                       "resources": [{"names": ["client", "openid", "federation"]}]}],
        "database": {"name": "psycopg2", "args": {"host": "127.0.0.1", "database": "synapse",
                                                 "user": "synapse", "password": synapse_password}},
        "matrix_authentication_service": {
            "enabled": True, "endpoint": "http://127.0.0.1:8091/auth/", "secret": shared,
        },
        "experimental_features": {"msc3266_enabled": True, "msc4222_enabled": True},
        "max_event_delay_duration": "24h",
        "rc_delayed_event_mgmt": {"per_second": 1, "burst_count": 20},
        "rc_message": {"per_second": 0.5, "burst_count": 30},
    }
    well_known_client = {"m.homeserver": {"base_url": public.url}}

    if rtc:
        transport = {"url": f"{rtc.websocket}/livekit/sfu", "livekit_service_url": f"{rtc.url}/livekit/jwt"}
        register_rtc_authorizer(name, rtc_internal or rtc)
        synapse["app_service_config_files"] = [str(RUNTIME / "rtc-registration.json")]
        synapse["experimental_features"].update(
            {"msc4143_enabled": True, "msc4502_enabled": True, "msc4512_enabled": True}
        )
        synapse["matrix_rtc"] = {"advertise_msc4195_stable": True, "transports": [
            {"type": "m.livekit", **transport}, {"type": "livekit", **transport},
        ]}
        well_known_client["org.matrix.msc4143.rtc_foci"] = [
            {"type": "livekit", "livekit_service_url": transport["livekit_service_url"]},
        ]
    else:
        print("Calls are off. Set MATRIX_RTC_URL to your matrix-rtc address to turn them on.", file=sys.stderr)
        remove_previews("rtc-registration.yaml")

    if turn:
        synapse["turn_shared_secret"] = secret("turn")
        synapse["turn_uris"] = turn.uris()

    assets = "/usr/local/share/mas-cli"
    mas = {
        "http": {"public_base": public.url + "/auth/", "listeners": [
            listener("web", 8091, ["discovery", "human", "oauth", "graphql", "adminapi",
                                     {"name": "assets", "path": f"{assets}/assets/"}], "/auth"),
            listener("compatibility", 8092, ["compat"]),
        ]},
        "database": {"uri": f"postgresql://mas:{mas_password}@127.0.0.1/mas?sslmode=disable"},
        "matrix": {"kind": "synapse", "homeserver": name,
                   "endpoint": "http://127.0.0.1:8008", "secret": shared},
        "templates": {"path": f"{assets}/templates/", "assets_manifest": f"{assets}/manifest.json",
                      "translations_path": f"{assets}/translations/"},
        "policy": {"wasm_module": f"{assets}/policy.wasm"},
        "secrets": {
            "encryption": secret("mas-encryption", secrets.token_hex),
            "keys": [{"key": secret("mas-rsa.pem", lambda: subprocess.check_output(
                ["openssl", "genpkey", "-quiet", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"]
            ))}],
        },
        "passwords": {"enabled": True, "schemes": [{"version": 1, "algorithm": "argon2id"}]},
    }
    if issuer := os.getenv("MATRIX_OIDC_ISSUER"):
        if not (client_id := os.getenv("MATRIX_OIDC_CLIENT_ID")):
            raise SystemExit("MATRIX_OIDC_CLIENT_ID is required when using an OIDC issuer")
        mas["upstream_oauth2"] = {"providers": [{
            "id": PROVIDER_ID, "issuer": issuer, "human_name": os.getenv("MATRIX_OIDC_NAME", "Pocket ID"),
            "client_id": client_id, "client_secret": oidc_client_secret(),
            "scope": "openid profile email", "token_endpoint_auth_method": "client_secret_basic",
            # Create the account from the provider's details without a confirmation screen.
            "claims_imports": {
                "skip_confirmation": True,
                "localpart": {"action": "require", "template": "{{ user.preferred_username }}"},
                "displayname": {"action": "force", "template": "{{ user.name }}"},
                "email": {"action": "force", "template": "{{ user.email }}"},
            },
        }]}

    force_reauth = os.getenv("MATRIX_OIDC_FORCE_REAUTH", "false").strip().lower()
    if force_reauth not in ("true", "false"):
        raise SystemExit("MATRIX_OIDC_FORCE_REAUTH must be true or false")
    logout = os.getenv("MATRIX_OIDC_BACKCHANNEL_LOGOUT", "do_nothing").strip()
    if logout not in ("do_nothing", "logout_browser_only", "logout_all"):
        raise SystemExit("Invalid MATRIX_OIDC_BACKCHANNEL_LOGOUT policy")
    if force_reauth == "true" or logout != "do_nothing":
        if not issuer:
            raise SystemExit("OIDC session policies require MATRIX_OIDC_ISSUER")
        if force_reauth == "true":
            mas["account"] = {"reauthentication_provider": PROVIDER_ID}
        if logout != "do_nothing":
            mas["upstream_oauth2"]["providers"][0]["on_backchannel_logout"] = logout

    synapse = resolve("synapse.yaml", synapse)
    mas = resolve("mas.yaml", mas)
    if force_reauth == "true" or logout != "do_nothing":
        providers = mas.get("upstream_oauth2", {}).get("providers", [])
        provider = next((p for p in providers if p.get("id") == PROVIDER_ID and p.get("enabled", True)), None)
        if not provider:
            raise SystemExit("OIDC session policies require the generated provider to be enabled")
        if force_reauth == "true" and mas.get("account", {}).get("reauthentication_provider") != PROVIDER_ID:
            raise SystemExit("mas.yaml conflicts with MATRIX_OIDC_FORCE_REAUTH")
        if logout != "do_nothing" and provider.get("on_backchannel_logout") != logout:
            raise SystemExit("mas.yaml conflicts with MATRIX_OIDC_BACKCHANNEL_LOGOUT")
    if not mas.get("passwords", {}).get("enabled", True) and not mas.get("upstream_oauth2", {}).get("providers"):
        raise SystemExit("mas.yaml turns off password sign-in and no OIDC provider is set, so nobody could sign in")
    if synapse.get("server_name") != name or mas.get("matrix", {}).get("homeserver") != name:
        raise SystemExit("Synapse and MAS must use the initialized MATRIX_SERVER_NAME")
    runtime_config("synapse.json", synapse, "matrix-synapse")
    runtime_config("mas.json", mas, "matrix-mas")
    if expected := mas.get("account", {}).get("reauthentication_provider"):
        # Older binaries may silently discard unknown settings. Never log the
        # configuration dump, which includes the provider's client secret.
        result = subprocess.run(
            ["mas-cli", "config", "dump", "--config", str(RUNTIME / "mas.json")],
            capture_output=True, check=False,
        )
        try:
            effective = yaml.safe_load(result.stdout) if result.returncode == 0 else {}
        except yaml.YAMLError:
            raise SystemExit("Unable to read the effective MAS configuration") from None
        if effective.get("account", {}).get("reauthentication_provider") != expected:
            raise SystemExit("MAS did not accept account.reauthentication_provider. Check the image and configuration.")
    element = resolve("element-web.yaml", {"default_server_config": {"m.homeserver": {
        "base_url": public.url, "server_name": name,
    }}, "disable_custom_urls": True, "disable_guests": True, **branding_defaults()})
    runtime_config("element.json", element, mode=0o644)
    runtime_config("well-known-client.json", well_known_client, mode=0o644)
    runtime_config("well-known-server.json", {"m.server": f"{public.hostname}:{public.port}"}, mode=0o644)

    admin = Path("/srv/element-admin/index.html").read_text()
    if admin.count("APP_CONFIG_PLACEHOLDER") != 1:
        raise SystemExit("Element Admin HTML does not have exactly one runtime configuration placeholder")
    admin_options = resolve("element-admin.yaml", {"serverName": name})
    injected = base64.b64encode(json.dumps(admin_options).encode()).decode()
    write(RUNTIME / "admin.html", admin.replace("APP_CONFIG_PLACEHOLDER", injected), mode=0o644)

    nginx = render_native("nginx.conf", "/opt/matrix-suite/nginx.conf", {
        "@SCHEME@": public.scheme, "@TRUST@": trust,
        "/data/config/nginx-extra.conf": str(RUNTIME / "nginx-extra.conf"),
    })
    write(RUNTIME / "nginx.conf", nginx)
    write(RUNTIME / "nginx-extra.conf", render_native("nginx-extra.conf", "/opt/matrix-suite/nginx-extra.conf"))
    write(RUNTIME / "supervisord.conf", render_native("supervisord.conf", "/opt/matrix-suite/supervisord.conf"))
    apply_config_owner(config_owner)
    if rtc:
        write(IDENTITY.parent / ".rtc-registered", "1\n", durable=True)
    if not IDENTITY.exists():
        write(IDENTITY, name + "\n", durable=True)


if __name__ == "__main__":
    main()
