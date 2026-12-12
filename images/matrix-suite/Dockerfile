# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
# Matrix Suite: Synapse, Matrix Authentication Service, Element Web, Element Admin
# and PostgreSQL. Build from the repository root:
#   docker build -f images/matrix-suite/Dockerfile -t matrix-suite:local .

FROM ghcr.io/penalte/matrix-authentication-service:1.31.0-penalte.1@sha256:0769ec4cc44e8a277a133ac1ff55737256a9c15c725d97c64e73ea45c1429780 AS mas
FROM oci.element.io/element-web:v1.12.36@sha256:8812792403c7b9f94c0cd433bd2eb8dd9f1eb8a7908261aece71c1d5e2540561 AS web

FROM ghcr.io/pnpm/pnpm:12@sha256:c1e1c5314d3d41c540c138073b33094f482ebbff3e8b6f80e3ad62157664377c AS pnpm
FROM node:26-trixie@sha256:dbb2466ce9312874d6fb2e7424c0b85a11ba3da17d1c322d0760c78c47d031ff AS admin
COPY --from=pnpm /opt/pnpm /opt/pnpm
ENV PATH="/opt/pnpm:${PATH}"
WORKDIR /app
ADD --checksum=sha256:7e28f7c3b0b808d01cafab4729aaa4d54fee0c9440b3abff79105a306da8f29f https://codeload.github.com/element-hq/element-admin/tar.gz/refs/tags/v0.1.21 /tmp/element-admin.tar.gz
COPY images/matrix-suite/build/prepare-admin.mjs /tmp/prepare-admin.mjs
RUN tar -xzf /tmp/element-admin.tar.gz --strip-components=1 \
    && node /tmp/prepare-admin.mjs \
    && pnpm install --frozen-lockfile \
    && pnpm run build

FROM oci.element.io/synapse:v1.167.0@sha256:f71842bcef5d2b5e233944500f60ac1e11220425dccb125f8e1212ec25e3138a
# CI passes the release version and commit. Local builds keep these defaults.
ARG VERSION=dev
ARG REVISION=unknown
LABEL org.opencontainers.image.title="PENALTE Matrix Suite" \
      org.opencontainers.image.description="Synapse, Matrix Authentication Service, Element Web, Element Admin and PostgreSQL" \
      org.opencontainers.image.source="https://github.com/penalte/matrix-stack" \
      org.opencontainers.image.documentation="https://github.com/penalte/matrix-stack#readme" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
USER root
# Keep the numeric accounts that existing appdata volumes already use.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx openssl postgresql-17 supervisor \
    && rm -rf /var/lib/apt/lists/* \
    && test "$(id -u postgres):$(id -g postgres)" = "100:102" \
    && groupadd --system --gid 999 matrix-mas \
    && groupadd --system --gid 998 matrix-synapse \
    && useradd --system --no-create-home --uid 999 --gid matrix-mas matrix-mas \
    && useradd --system --no-create-home --uid 998 --gid matrix-synapse matrix-synapse

COPY --from=mas /usr/local/bin/mas-cli /usr/local/bin/mas-cli
COPY --from=mas /usr/local/share/mas-cli /usr/local/share/mas-cli
COPY --from=web /app /srv/element-web
COPY --from=admin /app/dist /srv/element-admin
COPY images/shared/ /opt/matrix-suite/
COPY images/matrix-suite/runtime/ /opt/matrix-suite/
COPY LICENSE /usr/share/doc/matrix-suite/LICENSE
RUN chmod 0755 /opt/matrix-suite/entrypoint /opt/matrix-suite/healthcheck
VOLUME ["/data"]
EXPOSE 8080/tcp
STOPSIGNAL SIGTERM
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s CMD ["/opt/matrix-suite/healthcheck"]
ENTRYPOINT ["/opt/matrix-suite/entrypoint"]
