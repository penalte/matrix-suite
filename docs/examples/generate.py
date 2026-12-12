"""Write and check commented examples of the settings matrix-suite and matrix-rtc let you change.

Run from the repository root after changing a version in either Dockerfile:

    python3 docs/examples/generate.py

It reads the versions from images/*/Dockerfile and writes three files: synapse.yaml and mas.yaml
from Synapse's and MAS's configuration schemas, and postgresql.conf from PostgreSQL's own sample
in the matrix-suite image (MATRIX_SUITE_IMAGE, by default matrix-suite:local, so build it first).
Element Web, Element Admin, LiveKit, lk-jwt-service and Synapse's application service registration
publish no schema, so element-web.yaml, element-admin.yaml, livekit.yaml, rtc-auth.yaml and
rtc-registration.yaml are written by hand. The script checks each of them against that project's
list of options for the pinned version, and stops when one misses an option or names one that no
longer exists.
Every line of every file starts with #, so a copied file changes nothing until you remove the
first # from the lines you want. The notes are this project's own, and each file links to the
upstream reference.
"""

import json
import os
import re
import shutil
import subprocess
import textwrap
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "examples"
DOCKERFILE = (ROOT / "images" / "matrix-suite" / "Dockerfile").read_text()
RTC_DOCKERFILE = (ROOT / "images" / "matrix-rtc" / "Dockerfile").read_text()
SYNAPSE = re.search(r"/synapse:v([0-9]+\.[0-9]+\.[0-9]+)@", DOCKERFILE)[1]
MAS = re.search(r"/matrix-authentication-service:([0-9]+\.[0-9]+\.[0-9]+(?:-penalte\.[0-9]+)?)@", DOCKERFILE)[1]
ELEMENT_WEB = re.search(r"/element-web:v([0-9]+\.[0-9]+\.[0-9]+)@", DOCKERFILE)[1]
ELEMENT_ADMIN = re.search(r"/element-admin/tar\.gz/refs/tags/v([0-9]+\.[0-9]+\.[0-9]+) ", DOCKERFILE)[1]
POSTGRES = re.search(r" postgresql-([0-9]+) ", DOCKERFILE)[1]
LIVEKIT = re.search(r"/livekit-server:v([0-9]+\.[0-9]+\.[0-9]+)@", RTC_DOCKERFILE)[1]
LK_JWT = re.search(r"/lk-jwt-service/tar\.gz/refs/tags/v([0-9]+\.[0-9]+\.[0-9]+) ", RTC_DOCKERFILE)[1]
SUITE_IMAGE = os.getenv("MATRIX_SUITE_IMAGE", "matrix-suite:local")
SYNAPSE_RAW = f"https://raw.githubusercontent.com/element-hq/synapse/v{SYNAPSE}"
MAS_RAW = (f"https://raw.githubusercontent.com/penalte/matrix-authentication-service/{MAS}"
           if "-penalte." in MAS else f"https://raw.githubusercontent.com/element-hq/matrix-authentication-service/v{MAS}")
SYNAPSE_DOCS = (
    f"https://element-hq.github.io/synapse/v{SYNAPSE.rsplit('.', 1)[0]}"
    "/usage/configuration/config_documentation.html"
)
MAS_DOCS = "https://element-hq.github.io/matrix-authentication-service/reference/configuration.html"
PROVIDER_ID = "01KF5QNHKZBS6DVJN4WQMX68AG"


def download(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read().decode()


def flow(value):
    """Render a value on one line, as YAML."""
    text = yaml.safe_dump(value, default_flow_style=True, width=10_000, sort_keys=False).strip()
    return text.removesuffix("\n...").removesuffix("...").strip()


def wrap(text, prefix, indent=""):
    return textwrap.wrap(text, 96, initial_indent=prefix, subsequent_indent=prefix + indent)


def placeholder(node):
    """An empty value of the node's type, for settings without a default or example."""
    kinds = node.get("type", "string")
    kind = next((item for item in kinds if item != "null"), "string") if isinstance(kinds, list) else kinds
    return {"boolean": False, "integer": 0, "number": 0, "array": [], "object": {}}.get(kind, "")


# ---------------------------------------------------------------------------------------------
# Synapse
# ---------------------------------------------------------------------------------------------

SYNAPSE_MANAGED = {
    "server_name": "MATRIX_SERVER_NAME",
    "public_baseurl": "MATRIX_PUBLIC_URL",
    "listeners": "matrix-suite's internal listener, behind its nginx",
    "database": "the bundled PostgreSQL",
    "databases": "the bundled PostgreSQL",
    "matrix_authentication_service": "the bundled MAS",
    "signing_key_path": "/data/synapse/signing.key",
    "macaroon_secret_key": "secrets/synapse-macaroon",
    "media_store_path": "/data/synapse/media",
    "app_service_config_files": "calls, when MATRIX_RTC_URL is set. To add a bridge, also list "
                                "/run/matrix-suite/rtc-registration.json, because lists replace the default",
    "matrix_rtc": "calls, when MATRIX_RTC_URL is set",
    "turn_uris": "MATRIX_TURN_HOST and its ports",
    "turn_shared_secret": "secrets/turn, with MATRIX_TURN_HOST",
    "serve_server_wellknown": "matrix-suite's nginx, which serves /.well-known itself",
    "extra_well_known_client_content": "matrix-suite's nginx, which serves /.well-known itself",
    "pid_file": "the container's process supervisor",
    "daemonize": "the container's process supervisor",
    "print_pidfile": "the container's process supervisor",
    "log_config": "the container's log output",
    "tls_certificate_path": "your reverse proxy, which terminates TLS",
    "tls_private_key_path": "your reverse proxy, which terminates TLS",
}

SYNAPSE_UNAVAILABLE = {
    "modules": "modules need Python packages the image does not include",
    "manhole": "it needs a listener the container does not expose",
    "manhole_settings": "it needs a listener the container does not expose",
    "enable_metrics": "it needs a metrics listener the container does not expose",
    "use_frozen_dicts": "it is a development setting",
}

# Sections whose every option either cannot work in this container or is refused alongside MAS.
SYNAPSE_SKIPPED_SECTIONS = {
    "Modules": "modules need Python packages the image does not include",
    "Database": "matrix-suite runs the bundled PostgreSQL",
    "Logging": "logs go to the container's output",
    "Captcha": "MAS handles sign-up; its captcha is in mas.yaml",
    "User session management": "MAS manages sessions; Synapse refuses these options alongside it",
    "Single sign-on integration": "MAS handles sign-in; single sign-on belongs in mas.yaml",
    "Coordinating workers": "matrix-suite runs a single Synapse process",
    "Individual worker configuration": "matrix-suite runs a single Synapse process",
}

SYNAPSE_REFUSED = {
    "enable_registration", "enable_registration_captcha", "enable_3pid_changes", "password_config",
    "password_providers", "user_consent", "session_lifetime", "refresh_token_lifetime",
    "nonrefreshable_access_token_lifetime", "login_via_existing_session",
}

SYNAPSE_SECTION_NOTES = {
    "Registration": "MAS creates accounts, so sign-up settings belong in mas.yaml. Options for "
                    "Synapse's own sign-up flow have no effect here.",
    "TURN": "These are for one-to-one calls in clients that use Synapse's TURN settings. Element Call "
            "uses matrix-rtc instead.",
    "Ratelimiting": "matrix-suite sets rc_message and rc_delayed_event_mgmt for calls; values you set "
                    "replace them.",
    "Metrics": "matrix-suite turns report_stats off.",
}

SYNAPSE_NOTES = {
    "presence": "Share users' online status. Turning it off saves server load.",
    "require_auth_for_profile_requests": "Only signed-in users can look up profiles.",
    "limit_profile_requests_to_users_who_share_rooms": "Only show profiles to users who share a room.",
    "include_profile_data_on_invite": "Include the inviter's name and avatar in invites.",
    "allow_public_rooms_without_auth": "Let anyone read the public room directory without signing in.",
    "allow_public_rooms_over_federation": "Let other servers read your public room directory.",
    "default_room_version": "Room version for new rooms.",
    "block_non_admin_invites": "Only admins can send invites.",
    "enable_search": "Message search on the server.",
    "web_client_location": "Where to send browsers that open the server's root page.",
    "email": "Outgoing email for notifications. Put smtp_pass in a secret: smtp_pass: !secret smtp, "
             "with the file in secrets/overrides/synapse/smtp.",
    "admin_contact": "Contact address shown in some error messages.",
    "hs_disabled": "Maintenance mode: refuse all actions except by admins.",
    "hs_disabled_message": "Message shown in maintenance mode.",
    "limit_remote_rooms": "Refuse to join very large rooms on other servers.",
    "max_avatar_size": "Largest avatar file users can set.",
    "allowed_avatar_mimetypes": "Image types allowed as avatars.",
    "redaction_retention_period": "How long the content of deleted messages is kept.",
    "forgotten_room_retention_period": "How long rooms everyone left and forgot are kept.",
    "user_ips_max_age": "How long users' IP addresses and user agents are kept.",
    "delete_stale_devices_after": "Remove devices that have not been used for this long.",
    "retention": "Message retention policies: how long messages are kept.",
    "federation_domain_whitelist": "Federate only with these servers. An empty list turns federation off.",
    "allow_profile_lookup_over_federation": "Let other servers look up your users' profiles.",
    "allow_device_name_lookup_over_federation": "Let other servers see your users' device names.",
    "federation_ip_range_blacklist": "Addresses Synapse refuses to contact over federation.",
    "federation_verify_certificates": "Check other servers' TLS certificates. Keep this on: the example turns it off.",
    "max_upload_size": "Largest file users can upload. Raise your reverse proxy's limit to match.",
    "max_image_pixels": "Largest image Synapse makes thumbnails of.",
    "dynamic_thumbnails": "Make thumbnails at the size clients ask for.",
    "url_preview_enabled": "Link previews. Synapse also needs url_preview_ip_range_blacklist.",
    "url_preview_ip_range_blacklist": "Addresses link previews must never fetch, such as your LAN.",
    "media_retention": "Delete media that has not been used for this long.",
    "enable_media_repo": "Serve media from this server.",
    "enable_authenticated_media": "Require sign-in to download media.",
    "media_upload_limits": "Upload quotas per user over time.",
    "auto_join_rooms": "Rooms new users join automatically.",
    "autocreate_auto_join_rooms": "Create the auto-join rooms if they do not exist.",
    "user_directory": "Who appears in user search. search_all_users includes people you share no room with.",
    "encryption_enabled_by_default_for_room_type": "Turn on encryption by default for new rooms.",
    "server_notices": "Send notices to users from a system account.",
    "room_list_publication_rules": "Who can publish rooms to the public directory.",
    "alias_creation_rules": "Who can create room addresses.",
    "forget_rooms_on_leave": "Forget rooms automatically when users leave them.",
    "push": "Push notifications. include_content: false keeps message text out of push services.",
    "caches": "Cache sizes. Raise global_factor on a server with spare memory.",
    "event_cache_size": "Number of events kept in memory.",
    "report_stats": "Send anonymous usage statistics to matrix.org.",
    "trusted_key_servers": "Servers trusted to vouch for other servers' signing keys.",
    "auto_accept_invites": "Join rooms automatically when invited.",
    "track_puppeted_user_ips": "Track IP addresses of bridged users.",
    "limit_usage_by_mau": "Limit the number of monthly active users.",
    "max_mau_value": "Monthly active user limit.",
}


def synapse_sections(documentation):
    """Map each option to its section in the upstream configuration documentation."""
    sections, section = {}, "Other"
    for line in documentation.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif match := re.match(r"### `([a-z0-9_]+)`", line):
            sections.setdefault(match[1], section)
    return sections


# Upstream examples that Synapse itself refuses, replaced with values it accepts.
SYNAPSE_EXAMPLES = {
    "gc_min_interval": ["1s", "10s", "1m"],
    # Upstream sets force_tls without enable_tls, and a password in plain text.
    "email": {
        "smtp_host": "mail.example.org",
        "smtp_port": 587,
        "smtp_user": "matrix@example.org",
        "smtp_pass": "!secret smtp",
        "require_transport_security": True,
        "notif_from": "%(app)s <matrix@example.org>",
        "app_name": "Matrix",
        "enable_notifs": True,
        "client_base_url": "https://chat.example.org",
    },
}


def synapse_example(name, option):
    if name in SYNAPSE_EXAMPLES:
        return SYNAPSE_EXAMPLES[name]
    if option.get("examples"):
        example = option["examples"][0]
        # A few upstream examples give one item where Synapse wants a list.
        if "array" in option.get("type", []) and not isinstance(example, list):
            example = [example]
        return example
    if option.get("default") is not None:
        return option["default"]
    return placeholder(option)


def write_synapse():
    schema = yaml.safe_load(download(f"{SYNAPSE_RAW}/schema/synapse-config.schema.yaml"))
    sections = synapse_sections(download(f"{SYNAPSE_RAW}/docs/usage/configuration/config_documentation.md"))
    grouped, left_out = {}, {"managed": [], "unavailable": [], "refused": [], "sections": {}}
    for name, option in schema["properties"].items():
        section = sections.get(name, "Other")
        if option.get("io.element.undocumented"):
            continue
        if name.endswith("_path") and name.removesuffix("_path") in SYNAPSE_MANAGED:
            SYNAPSE_MANAGED[name] = SYNAPSE_MANAGED[name.removesuffix("_path")]
        if name in SYNAPSE_MANAGED:
            left_out["managed"].append(name)
        elif name in SYNAPSE_UNAVAILABLE:
            left_out["unavailable"].append(name)
        elif name in SYNAPSE_REFUSED:
            left_out["refused"].append(name)
        elif section in SYNAPSE_SKIPPED_SECTIONS:
            left_out["sections"].setdefault(section, []).append(name)
        else:
            grouped.setdefault(section, []).append((name, option))

    lines = [
        f"## Synapse {SYNAPSE} settings for matrix-suite's config/synapse.yaml.",
        "##",
        "## Every line starts with #. To use a setting, remove the first # from its lines, then",
        "## restart matrix-suite. Lines that start with ## stay comments.",
        "## Your settings merge over matrix-suite's own; config-effective/synapse.yaml shows the result.",
        "## Nested settings merge key by key, and a list replaces the default list.",
        "## Keep secrets out of this file: write key: !secret name, and put the value in",
        "## secrets/overrides/synapse/name, owned by root with mode 0600.",
        f"## Reference: {SYNAPSE_DOCS}",
        "##",
        "## Left out, because matrix-suite sets them:",
    ]
    for name in left_out["managed"]:
        lines += wrap(f"{name}: {SYNAPSE_MANAGED[name]}", "##   ", "  ")
    lines += ["##", "## Left out, because they cannot work in this container:"]
    for name in left_out["unavailable"]:
        lines += wrap(f"{name}: {SYNAPSE_UNAVAILABLE[name]}", "##   ", "  ")
    lines += ["##", "## Left out, because Synapse refuses them alongside MAS:"]
    lines += wrap(", ".join(left_out["refused"]), "##   ")
    for section, names in left_out["sections"].items():
        lines += ["##"] + wrap(f"Left out from {section}, because {SYNAPSE_SKIPPED_SECTIONS[section]}:", "## ")
        lines += wrap(", ".join(names), "##   ")

    for section, options in grouped.items():
        lines += ["", "", f"## {'=' * 4} {section} {'=' * max(4, 88 - len(section))}"]
        if note := SYNAPSE_SECTION_NOTES.get(section):
            lines += wrap(note, "## ")
        for name, option in options:
            lines.append("")
            if note := SYNAPSE_NOTES.get(name):
                lines += wrap(note, "## ")
            if name.endswith("_path") and name.removesuffix("_path") in schema["properties"]:
                lines += wrap(f"Reads {name.removesuffix('_path')} from a file instead. Set only one of the two.", "## ")
            if option.get("default") is not None:
                default = flow(option["default"])
                lines.append(f"## Default: {default if len(default) <= 80 else default[:77] + '...'}")
            lines.append(f"## {SYNAPSE_DOCS}#{name}")
            block = yaml.safe_dump({name: synapse_example(name, option)}, sort_keys=False,
                                   default_flow_style=False, width=10_000, allow_unicode=True)
            block = block.replace("'!secret smtp'", "!secret smtp")
            lines += ["#" + line for line in block.splitlines()]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------
# MAS
# ---------------------------------------------------------------------------------------------

MAS_SECTIONS = {
    "branding": "Names and links on MAS's pages and in its emails.",
    "account": "What people can change about their own account, and password sign-up and recovery.",
    "passwords": "Password sign-in. With enabled: false only single sign-on remains; matrix-suite "
                 "refuses that when no provider is set.",
    "email": "Outgoing email, for verifying addresses and password recovery.",
    "captcha": "A captcha on password sign-up and other forms.",
    "rate_limiting": "How many attempts are allowed: a burst, then a steady rate per second.",
    "upstream_oauth2": f"The single sign-on provider matrix-suite generates from MATRIX_OIDC_*. Keep "
                       f"id {PROVIDER_ID} and write only what you change: matrix-suite merges it into "
                       f"the generated provider, which keeps the issuer, client ID and secret.",
    "policy": "Rules checked on sign-up, email addresses, OAuth clients and requests.",
    "experimental": "Session and token lifetimes. MAS may rename these in later versions.",
    "oauth": "OAuth protocol options.",
    "clients": "OAuth clients registered ahead of time. Element Web and Element Admin do not need one.",
    "telemetry": "Tracing, metrics and error reporting to external services.",
    "http": "MAS's web server. matrix-suite sets its listeners and public address.",
}

MAS_SKIPPED = {
    "http.listeners", "http.public_base", "http.issuer", "passwords.schemes", "email.password_file",
    "upstream_oauth2.providers.id", "upstream_oauth2.providers.issuer", "upstream_oauth2.providers.client_id",
    "upstream_oauth2.providers.client_secret", "upstream_oauth2.providers.client_secret_file",
    "upstream_oauth2.providers.token_endpoint_auth_method", "upstream_oauth2.providers.synapse_idp_id",
}

MAS_NOTES = {
    "branding.service_name": "Name shown on pages and in emails.",
    "branding.policy_uri": "Link to your privacy policy.",
    "branding.tos_uri": "Link to your terms of service; people accept them on sign-up.",
    "branding.imprint": "Legal text at the bottom of pages.",
    "account.reauthentication_provider": "Require fresh OIDC sign-in for OAuth and compatibility SSO approvals. "
                                          "MATRIX_OIDC_FORCE_REAUTH=true sets this to the generated provider ID.",
    "account.email_change_allowed": "Let people change their email address.",
    "account.displayname_change_allowed": "Let people change their display name.",
    "account.password_registration_enabled": "Let people sign up with a password. Needs password "
                                             "sign-in, and email unless you turn off the next setting.",
    "account.password_registration_email_required": "Require a verified email address for password sign-up.",
    "account.password_change_allowed": "Let people change their password.",
    "account.password_recovery_enabled": "Let people reset a forgotten password by email.",
    "account.password_registration_token_required": "Require a registration token for password sign-up. "
                                                    "Create tokens in Element Admin.",
    "account.account_deactivation_allowed": "Let people delete their own account.",
    "account.login_with_email_allowed": "Let people sign in with their email address.",
    "account.registration_token_required": "Older name for password_registration_token_required.",
    "passwords.enabled": "Offer the username and password form.",
    "passwords.minimum_complexity": "Required password strength, from 0 (weakest) to 4 (strongest).",
    "email.from": "Sender address.",
    "email.reply_to": "Reply-to address.",
    "email.transport": "smtp sends through a mail server; blackhole sends nothing.",
    "email.mode": "How to connect to the SMTP server.",
    "email.password": "SMTP password. Use password: !secret smtp, with the value in "
                      "secrets/overrides/mas/smtp, owned by root with mode 0600.",
    "captcha.service": "Captcha provider.",
    "captcha.secret_key": "Use secret_key: !secret captcha, with the value in secrets/overrides/mas/captcha.",
    "upstream_oauth2.providers.human_name": "Name on the sign-in button. MATRIX_OIDC_NAME also sets it.",
    "upstream_oauth2.providers.brand_name": "Brand icon for the button, such as google, github, apple or gitlab.",
    "upstream_oauth2.providers.enabled": "Turn the provider off without removing it.",
    "upstream_oauth2.providers.scope": "Scopes requested from the provider.",
    "upstream_oauth2.providers.fetch_userinfo": "Read claims from the provider's userinfo endpoint too.",
    "upstream_oauth2.providers.claims_imports": "How the account is built from the provider's claims.",
    "upstream_oauth2.providers.claims_imports.skip_confirmation":
        "Create the account without a confirmation screen. Needs localpart set to require, and no suggest.",
    "upstream_oauth2.providers.claims_imports.localpart.template":
        "Jinja template over the provider's claims, such as {{ user.preferred_username }}.",
    "upstream_oauth2.providers.claims_imports.localpart.on_conflict":
        "What to do when the username already exists.",
    "upstream_oauth2.providers.registration_token_required":
        "Require a registration token to create an account through this provider.",
    "experimental.access_token_ttl": "Access token lifetime, in seconds.",
    "experimental.compat_token_ttl": "Lifetime of tokens for older clients, in seconds.",
    "experimental.inactive_session_expiration": "Sign out sessions that stay inactive for a while.",
    "experimental.session_limit": "Limit how many sessions each user can have.",
    "oauth.device_code_grant_enabled": "Sign in devices such as TVs with a code shown on screen.",
    "http.trusted_proxies": "Addresses whose X-Forwarded-For header MAS trusts.",
}

# The provider settings matrix-suite generates, shown in place of MAS's defaults.
GENERATED_PROVIDER = {
    "human_name": "Pocket ID",
    "scope": "openid profile email",
    "claims_imports": {
        "skip_confirmation": True,
        "localpart": {"action": "require", "template": "{{ user.preferred_username }}"},
        "displayname": {"action": "force", "template": "{{ user.name }}"},
        "email": {"action": "force", "template": "{{ user.email }}"},
    },
}
GENERATED = {"passwords.enabled": True}

# MAS passes policy.data to its policy unchecked, so the schema does not describe it.
MAS_POLICY = """\
#policy:
#  data:
#    ## Users who may request admin access. mas-cli manage promote-admin is the usual way.
#    admin_users: []
#    ## Client IDs that may request admin access with a client credentials grant.
#    admin_clients: []
#    ## Dynamic client registration.
#    client_registration:
#      allow_host_mismatch: false
#      allow_insecure_uris: false
#      allow_missing_client_uri: false
#    ## Usernames people can pick. Each list takes literals, substrings, regexes, prefixes and suffixes.
#    registration:
#      allowed_usernames:
#        literals: []
#        regexes: []
#      banned_usernames:
#        literals: [admin, root]
#        prefixes: [admin-]
#    ## Email addresses people can add.
#    emails:
#      allowed_addresses:
#        suffixes: ["@example.org"]
#      banned_addresses:
#        literals: []
#    ## Requests to refuse.
#    requester:
#      banned_ips: []
#      banned_user_agents:
#        substrings: []
"""


class MasSchema:
    def __init__(self, schema):
        self.schema = schema
        self.definitions = schema["definitions"]

    def resolve(self, node):
        """Follow references, keeping the outer description and default."""
        node = dict(node)
        while True:
            if "$ref" in node:
                target = self.definitions[node.pop("$ref").rsplit("/", 1)[1]]
                node = {**target, **node}
            elif len(node.get("allOf", [])) == 1:
                node = {**self.resolve(node.pop("allOf")[0]), **node}
            elif "anyOf" in node:
                options = [item for item in node["anyOf"] if item.get("type") != "null"]
                if len(options) != 1:
                    return node
                node.pop("anyOf")
                node = {**self.resolve(options[0]), **node}
            else:
                return node

    @staticmethod
    def choices(node):
        if "enum" in node:
            return [value for value in node["enum"] if value is not None]
        variants = node.get("oneOf") or []
        if variants and all("const" in variant for variant in variants):
            return [variant["const"] for variant in variants]
        return None

    @staticmethod
    def stated_default(node):
        """Return the default a description states, as in "Defaults to `true`", or None."""
        match = re.search(r"[Dd]efaults?\s+(?:to|is)\s+`([^`]+)`", node.get("description", ""))
        return yaml.safe_load(match[1]) if match else None

    def value(self, node, inherited):
        """Return the value to show, and whether it is a real default rather than a placeholder."""
        if inherited is not None:
            return inherited, True
        if "default" in node:
            return node["default"], True
        if (stated := self.stated_default(node)) is not None:
            return stated, True
        if choices := self.choices(node):
            return choices[0], False
        return placeholder(node), False

    def render(self, path, key, node, depth, lines, inherited=None):
        if path in MAS_SKIPPED:
            return
        node = self.resolve(node)
        pad = "  " * depth
        if note := MAS_NOTES.get(path):
            lines += wrap(note, f"#{pad}## " if depth else "## ")
        if choices := self.choices(node):
            lines += wrap("One of: " + ", ".join(str(choice) for choice in choices), f"#{pad}## ")
        properties = node.get("properties")
        items = self.resolve(node["items"]) if node.get("type") == "array" and "items" in node else None
        if properties:
            lines.append(f"#{pad}{key}:")
            defaults = inherited if isinstance(inherited, dict) else node.get("default") or {}
            for name, child in properties.items():
                self.render(f"{path}.{name}", name, child, depth + 1, lines, defaults.get(name))
        elif items and items.get("properties"):
            lines.append(f"#{pad}{key}:")
            lines.append(f"#{pad}  -")
            for name, child in items["properties"].items():
                self.render(f"{path}.{name}", name, child, depth + 2, lines)
        else:
            if path == "account.reauthentication_provider":
                value, known = PROVIDER_ID, False
            else:
                value, known = self.value(node, inherited if inherited is not None else GENERATED.get(path))
            lines.append(f"#{pad}{key}: {flow(value)}" + ("" if known else "  ## placeholder"))


def write_mas():
    schema = MasSchema(json.loads(download(f"{MAS_RAW}/docs/config.schema.json")))
    lines = [
        f"## MAS {MAS} settings for matrix-suite's config/mas.yaml.",
        "##",
        "## Every line starts with #. To use a setting, remove the first # from its line and from",
        "## the lines of the sections it sits in, then restart matrix-suite. Lines that start with ##",
        "## stay comments. Uncomment only the settings you change. Values are MAS's defaults, or",
        "## matrix-suite's where it sets them; values marked placeholder are examples to replace.",
        "## Your settings merge over matrix-suite's own; config-effective/mas.yaml shows the result.",
        "## Keep secrets out of this file: write key: !secret name, and put the value in",
        "## secrets/overrides/mas/name, owned by root with mode 0600.",
        f"## Reference: {MAS_DOCS}",
        "##",
        "## Left out, because matrix-suite sets them: database, matrix, secrets, templates, the",
        "## policy module, password hashing, MAS's listeners and public address, and the provider's",
        "## id, issuer, client ID, client secret and client authentication.",
    ]
    properties = schema.schema["properties"]
    for key, note in MAS_SECTIONS.items():
        lines += ["", "", f"## {'=' * 4} {key} {'=' * max(4, 88 - len(key))}"]
        lines += wrap(note, "## ")
        lines.append(f"## {MAS_DOCS}#{key}")
        if key == "policy":
            lines += MAS_POLICY.rstrip("\n").splitlines()
        elif key == "upstream_oauth2":
            providers = schema.resolve(properties[key])["properties"]["providers"]
            provider = schema.resolve(schema.resolve(providers)["items"])
            lines += [f"#{key}:", "#  providers:", f"#    - id: {PROVIDER_ID}"]
            for name, child in provider["properties"].items():
                schema.render(f"{key}.providers.{name}", name, child, 3, lines, GENERATED_PROVIDER.get(name))
        else:
            schema.render(key, key, properties[key], 0, lines)
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------
# PostgreSQL
# ---------------------------------------------------------------------------------------------

# matrix-suite passes these on PostgreSQL's command line, which wins over any file, or Synapse and
# MAS depend on them.
POSTGRES_MANAGED = ("listen_addresses", "unix_socket_directories", "port")
POSTGRES_SKIPPED_SECTIONS = ("FILE LOCATIONS", "CONFIG FILE INCLUDES", "CUSTOMIZED OPTIONS")
# Built-in values PostgreSQL refuses in the container, replaced with the ones initdb set there.
POSTGRES_VALUES = {"lc_messages": "'C'"}


def postgres_sample():
    """Read the sample from the image: Debian's copy adds settings that upstream's lacks."""
    # Under WSL without Docker Desktop's integration, docker is a stub and docker.exe works.
    docker = shutil.which("docker.exe") or shutil.which("docker")
    if not docker:
        raise SystemExit("Reading PostgreSQL's sample needs Docker and the matrix-suite image")
    path = f"/usr/share/postgresql/{POSTGRES}/postgresql.conf.sample"
    result = subprocess.run([docker, "run", "--rm", "--entrypoint", "cat", SUITE_IMAGE, path],
                            capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f"Cannot read {path} from {SUITE_IMAGE}: {result.stderr.strip()}")
    return result.stdout


def write_postgres():
    sample = postgres_sample().replace("\r\n", "\n").splitlines()
    sections, title = {}, None
    for index, line in enumerate(sample):
        if line.startswith("#---") and index + 2 < len(sample) and sample[index + 2].startswith("#---"):
            title = sample[index + 1].lstrip("# ").strip()
            sections[title] = [line]
        elif title:
            sections[title].append(line)
    lines = [
        f"# PostgreSQL {POSTGRES} settings for matrix-suite's config/postgresql.conf.",
        "#",
        "# This is PostgreSQL's own sample file. Each setting's line starts with # directly followed",
        "# by its name, and shows PostgreSQL's built-in default. To use a setting, remove that #, then",
        "# restart matrix-suite. Lines with a space after the # are comments.",
        "# " + ", ".join(POSTGRES_VALUES) + " shows the value matrix-suite's database was created with,",
        "# because PostgreSQL refuses the built-in one in the container.",
        "# PostgreSQL reads this file after the one it created, so your values win. There is no",
        "# preview in config-effective; to see a value, run:",
        "#   docker exec matrix-suite runuser -u postgres -- psql -c 'SHOW shared_buffers'",
        "# The settings most worth changing are shared_buffers and work_mem under RESOURCE USAGE, and",
        "# effective_cache_size under QUERY TUNING.",
        f"# Reference: https://www.postgresql.org/docs/{POSTGRES}/runtime-config.html",
        "#",
        "# Left out, because matrix-suite sets them: the file locations, listen_addresses,",
        "# unix_socket_directories, and port, which Synapse and MAS connect to. Also left out: the",
        "# include directives.",
    ]
    managed = re.compile(r"#(" + "|".join(POSTGRES_MANAGED) + r") = ")
    for title, section in sections.items():
        if title in POSTGRES_SKIPPED_SECTIONS:
            continue
        lines += ["", ""]
        skipping = False
        while section and not section[-1]:
            section.pop()
        for line in section:
            if managed.match(line):
                skipping = True
            elif skipping and re.match(r"\t+#", line):
                continue
            else:
                skipping = False
                if (match := re.match(r"#([a-z_]+) = (\S+)", line)) and match[1] in POSTGRES_VALUES:
                    line = line.replace(f" = {match[2]}", f" = {POSTGRES_VALUES[match[1]]}", 1)
                lines.append(line)
    text = "\n".join(lines).rstrip("\n") + "\n"
    for name, value in POSTGRES_VALUES.items():
        assert re.search(rf"^#{name} = {re.escape(value)}\s", text, re.M), f"postgresql.conf: {name} not replaced"
    for name in POSTGRES_MANAGED:
        assert not re.search(rf"^#{name} = ", text, re.M), f"postgresql.conf: {name} is still listed"
    # Continuation comments start with tabs.
    assert all(line.lstrip().startswith("#") or not line for line in text.splitlines()), "postgresql.conf: uncommented line"
    return text


# ---------------------------------------------------------------------------------------------
# Files written by hand
# ---------------------------------------------------------------------------------------------

class OverrideLoader(yaml.SafeLoader):
    """Reads !secret references as matrix-suite's override files do."""


OverrideLoader.add_constructor("!secret", lambda loader, node: loader.construct_scalar(node))


def uncommented(text):
    """The file's settings, with every one uncommented."""
    return yaml.load("\n".join(line[1:] for line in text.splitlines()), OverrideLoader) or {}


def key_names(value):
    """Every mapping key, at any depth."""
    if isinstance(value, dict):
        return set(map(str, value)) | {name for item in value.values() for name in key_names(item)}
    if isinstance(value, list):
        return {name for item in value for name in key_names(item)}
    return set()


def key_paths(value, prefix=""):
    """Every mapping key as a dotted path; lists add nothing to the path."""
    paths = set()
    if isinstance(value, dict):
        for key, item in value.items():
            paths.add(prefix + str(key))
            paths |= key_paths(item, f"{prefix}{key}.")
    elif isinstance(value, list):
        for item in value:
            paths |= key_paths(item, prefix)
    return paths


def compare(filename, upstream, written, left_out, covers=lambda name, known: name in known):
    """Problems with a hand-written file: upstream options it misses, and names upstream lacks."""
    problems = []
    if missing := sorted(name for name in upstream - written
                         if not any(name == out or name.startswith(out + ".") for out in left_out)):
        problems.append(f"{filename} misses {', '.join(missing)}: add each, or list it as left out")
    if unknown := sorted(name for name in written if not covers(name, upstream)):
        problems.append(f"{filename} has {', '.join(unknown)}, which this version does not list")
    return problems


ELEMENT_WEB_LEFT_OUT = {
    "default_server_config", "default_server_name", "default_hs_url", "default_is_url", "fallback_hs_url",
    "sync_timeline_limit", "latex_maths_delims", "dangerously_allow_unsafe_and_insecure_passwords",
}

ELEMENT_ADMIN_LEFT_OUT = {"serverName"}

RTC_REGISTRATION_LEFT_OUT = {
    "as_token", "hs_token", "url", "io.element.msc4502.scopes", "io.element.msc4512.proxy_prefix",
    "io.element.msc4512.proxy_url", "protocols", "receive_ephemeral", "de.sorunome.msc2409.push_ephemeral",
    "org.matrix.msc3202", "io.element.msc4190",
}

RTC_AUTH_LEFT_OUT = {
    "LIVEKIT_URL", "LIVEKIT_KEY", "LIVEKIT_SECRET_FROM_FILE", "LIVEKIT_AS_REGISTRATION_FILE",
    "LIVEKIT_HS_SERVER_NAME", "LIVEKIT_JWT_BIND", "LIVEKIT_ROOM_SERVICE_URL", "LIVEKIT_LOCAL_FEDERATION_URL",
    "LIVEKIT_SECRET", "LIVEKIT_KEY_FILE", "LIVEKIT_KEY_FROM_FILE", "LIVEKIT_AS_TOKEN", "LIVEKIT_HS_TOKEN",
    "LIVEKIT_JWT_PORT", "LIVEKIT_FULL_ACCESS_HOMESERVERS", "LIVEKIT_INSECURE_SKIP_VERIFY_TLS",
}

# LiveKit's sample is checked by name, so this lists the left-out sections and every name in them.
LIVEKIT_LEFT_OUT = {
    # matrix-rtc sets these.
    "port", "keys", "key1", "key2", "webhook", "api_key", "urls", "tcp_port", "udp_port",
    "port_range_start", "port_range_end", "use_external_ip", "node_ip", "auto_create",
    "turn_servers", "host", "protocol", "secret", "secret_file", "ttl", "username", "credential",
    "credentials_file",
    # Several LiveKit servers.
    "redis", "address", "db", "password", "sentinel_master_name", "sentinel_addresses", "sentinel_username",
    "sentinel_password", "tls", "insecure", "server_name", "ca_cert_file", "client_cert_file",
    "client_key_file", "cluster_addresses", "region", "node_selector", "kind", "sort_by", "algorithm",
    "sysload_limit", "regions", "name", "lat", "lon", "signal_relay", "retry_timeout", "min_retry_interval",
    "max_retry_interval", "stream_buffer_size", "psrpc", "max_attempts", "timeout", "backoff", "buffer_size",
    "compression", "quality", "threshold", "max_decompressed_size",
    # Services and ports matrix-rtc does not have.
    "turn", "tls_port", "relay_range_start", "relay_range_end", "per_user_relay_allocation_limit",
    "per_allocation_permission_limit", "external_tls", "proxy_protocol", "proxy_protocol_trusted_cidrs",
    "domain", "cert_file", "key_file", "ttl_seconds", "allow_restricted_peer_cidrs", "deny_peer_cidrs",
    "ingress", "rtmp_base_url", "whip_base_url", "enable_udp_url_pull", "prometheus", "room_exclude_regex",
    "debug_handler_port",
}
# Words in the sample's prose that look like settings.
LIVEKIT_PROSE = {"approximate", "default", "optional"}


def element_web_options():
    """Dotted names of Element Web's options, from its WebConfigJson type."""
    source = download(f"https://raw.githubusercontent.com/element-hq/element-web/v{ELEMENT_WEB}"
                      "/packages/shared-types/lib/config.json.d.ts")
    block = source.split("export interface WebConfigJson", 1)[1].split("\n}\n", 1)[0]
    paths, stack = set(), []
    for line in block.splitlines():
        if match := re.match(r"^( +)([a-z_0-9]+)\??:", line):
            stack = stack[:(len(match[1]) - 4) // 4] + [match[2]]
            paths.add(".".join(stack))
    return paths


def check_hand_written(filename, problems):
    text = (OUT / filename).read_text()
    check(filename, text)
    settings = uncommented(text)
    if filename == "element-web.yaml":
        assert text.startswith(f"## Element Web {ELEMENT_WEB} "), f"{filename}: not for Element Web {ELEMENT_WEB}"
        # Options such as setting_defaults take names of their own, so any name below an option is fine.
        problems += compare(filename, element_web_options(), key_paths(settings), ELEMENT_WEB_LEFT_OUT,
                            lambda name, known: any(name == option or name.startswith(option + ".")
                                                    for option in known))
    elif filename == "element-admin.yaml":
        assert text.startswith(f"## Element Admin {ELEMENT_ADMIN} "), f"{filename}: not for Element Admin {ELEMENT_ADMIN}"
        source = download(f"https://raw.githubusercontent.com/element-hq/element-admin/v{ELEMENT_ADMIN}/src/config.ts")
        schema = source.split("const AppConfigSchema = v.object({", 1)[1].split("\n});", 1)[0]
        problems += compare(filename, set(re.findall(r"^  ([A-Za-z_]+):", schema, re.M)),
                            set(settings), ELEMENT_ADMIN_LEFT_OUT)
    elif filename == "rtc-registration.yaml":
        assert text.startswith(f"## Synapse {SYNAPSE} "), f"{filename}: not for Synapse {SYNAPSE}"
        source = download(f"{SYNAPSE_RAW}/synapse/config/appservice.py")
        loader = source.split("def _load_appservice(", 1)[1]
        problems += compare(filename, set(re.findall(r'as_info(?:\.get\(\s*|\[)"([^"]+)"', loader)),
                            set(settings), RTC_REGISTRATION_LEFT_OUT)
    elif filename == "rtc-auth.yaml":
        assert text.startswith(f"## lk-jwt-service {LK_JWT} "), f"{filename}: not for lk-jwt-service {LK_JWT}"
        raw = f"https://raw.githubusercontent.com/element-hq/lk-jwt-service/v{LK_JWT}"
        sources = [download(f"{raw}/{path}") for path in ("src/config.rs", "src/main.rs", "docs/configuration.md")]
        sources.append((ROOT / "images" / "matrix-rtc" / "build" / "patch-lk-jwt-service.py").read_text())
        variables = {name for source in sources for name in re.findall(r'["`]((?:LIVEKIT|SSL)_[A-Z0-9_]+)["`]', source)}
        problems += compare(filename, variables, set(settings), RTC_AUTH_LEFT_OUT)
    elif filename == "livekit.yaml":
        assert text.startswith(f"## LiveKit {LIVEKIT} "), f"{filename}: not for LiveKit {LIVEKIT}"
        sample = download(f"https://raw.githubusercontent.com/livekit/livekit/v{LIVEKIT}/config-sample.yaml")
        names = {match[1] for line in sample.splitlines()
                 if (match := re.match(r"^[#\s-]*([a-z][a-z0-9_]*):(\s|$)", line))} - LIVEKIT_PROSE
        problems += compare(filename, names, key_names(settings), LIVEKIT_LEFT_OUT)


def check(name, text):
    assert all(line.startswith("#") or not line for line in text.splitlines()), f"{name}: uncommented line"
    assert yaml.safe_load(text) is None, f"{name}: the file must change nothing as it is"
    # With every setting uncommented, the file must still be one YAML mapping.
    assert isinstance(uncommented(text), dict), f"{name}: uncommented settings are not a mapping"


for filename, text in (("synapse.yaml", write_synapse()), ("mas.yaml", write_mas()),
                       ("postgresql.conf", write_postgres())):
    if filename.endswith(".yaml"):
        check(filename, text)
    (OUT / filename).write_text(text)
    print(f"Wrote docs/examples/{filename}: {len(text.splitlines())} lines")

problems = []
for filename in ("element-web.yaml", "element-admin.yaml", "rtc-registration.yaml", "livekit.yaml", "rtc-auth.yaml"):
    check_hand_written(filename, problems)
if problems:
    raise SystemExit("\n".join(problems))
print("The hand-written examples cover every option of the pinned versions")
