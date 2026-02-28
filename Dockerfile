# syntax=docker/dockerfile:1
ARG RUST_VERSION=1.93.1
ARG BUILD_ENV=local

# 1. Base image with cargo-chef
FROM lukemathwalker/cargo-chef:latest-rust-${RUST_VERSION} AS chef
WORKDIR /workspace
ENV CARGO_HOME=/usr/local/cargo \
    CARGO_TARGET_DIR=/workspace/target \
    PATH=/usr/local/cargo/bin:$PATH

RUN apt-get update && apt-get install -y \
    mold \
    clang \
    cmake \
    curl \
    ripgrep \
    pkg-config \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/* \
    && rustup component add --toolchain ${RUST_VERSION} rustfmt clippy

# 2. Build tool binaries once
FROM chef AS tools-builder
ARG SCCACHE_VERSION=0.14.0
ARG BACON_VERSION=3.22.0
ARG CARGO_MAKE_VERSION=0.37.24
ARG CARGO_DENY_VERSION=0.19.0
ARG CARGO_MACHETE_VERSION=0.9.1
ARG CARGO_NEXTEST_VERSION=0.9.129

RUN --mount=type=cache,target=${CARGO_HOME}/registry,sharing=locked \
    --mount=type=cache,target=/opt/sccache,sharing=shared \
    curl -L --proto '=https' --tlsv1.2 -sSf \
      https://raw.githubusercontent.com/cargo-bins/cargo-binstall/main/install-from-binstall-release.sh | bash && \
    cargo binstall -y --root /usr/local/cargo sccache@${SCCACHE_VERSION} && \
    cargo binstall -y --root /usr/local/cargo bacon@${BACON_VERSION} && \
    cargo binstall -y --root /usr/local/cargo cargo-make@${CARGO_MAKE_VERSION} && \
    cargo binstall -y --root /usr/local/cargo cargo-deny@${CARGO_DENY_VERSION} && \
    cargo binstall -y --root /usr/local/cargo cargo-machete@${CARGO_MACHETE_VERSION} && \
    cargo binstall -y --root /usr/local/cargo cargo-nextest@${CARGO_NEXTEST_VERSION}

# 3. Generate dependency recipe
FROM chef AS planner
COPY . .
RUN cargo chef prepare --recipe-path recipe.json

# 4. Release dependency build base
FROM chef AS builder-base
COPY --from=tools-builder /usr/local/cargo/bin/sccache /usr/local/cargo/bin/sccache
ENV RUSTC_WRAPPER=/usr/local/cargo/bin/sccache \
    SCCACHE_DIR=/opt/sccache \
    SCCACHE_IDLE_TIMEOUT=600
COPY --from=planner /workspace/recipe.json recipe.json
RUN --mount=type=cache,target=${CARGO_HOME}/registry,sharing=locked \
    --mount=type=cache,target=${CARGO_HOME}/git,sharing=locked \
    --mount=type=cache,target=/workspace/target,sharing=locked \
    --mount=type=cache,target=/opt/sccache,sharing=shared \
    cargo chef cook --release --recipe-path recipe.json

# 4-2. Dependency build base for dev/test
FROM chef AS dev-base-build
COPY --from=tools-builder /usr/local/cargo/bin/sccache /usr/local/cargo/bin/sccache
ENV RUSTC_WRAPPER=/usr/local/cargo/bin/sccache \
    SCCACHE_DIR=/opt/sccache \
    SCCACHE_IDLE_TIMEOUT=600
COPY --from=planner /workspace/recipe.json recipe.json

# Local dev: keep BuildKit cache mounts for fast rebuild
FROM dev-base-build AS dev-base-local
RUN --mount=type=cache,target=${CARGO_HOME}/registry,sharing=locked \
    --mount=type=cache,target=${CARGO_HOME}/git,sharing=locked \
    --mount=type=cache,target=/workspace/target,sharing=locked \
    --mount=type=cache,target=/opt/sccache,sharing=shared \
    cargo chef cook --recipe-path recipe.json --all-targets --all-features

# CI: persist deps in image layers
FROM dev-base-build AS dev-base-ci
ENV CARGO_PROFILE_DEV_DEBUG=0 \
    CARGO_PROFILE_TEST_DEBUG=0
RUN --mount=type=cache,target=/opt/sccache,sharing=shared \
    cargo chef cook --check --recipe-path recipe.json --all-targets --all-features && \
    cargo chef cook --recipe-path recipe.json --all-targets --all-features

FROM dev-base-${BUILD_ENV} AS dev-base

# 5. Release builder for runtime
FROM builder-base AS builder
ARG APP_BIN=server
COPY . .
RUN --mount=type=cache,target=${CARGO_HOME}/registry,sharing=locked \
    --mount=type=cache,target=${CARGO_HOME}/git,sharing=locked \
    --mount=type=cache,target=${CARGO_TARGET_DIR},sharing=locked \
    --mount=type=cache,target=/opt/sccache,sharing=shared \
    cargo build --release -p ${APP_BIN} && \
    cp ${CARGO_TARGET_DIR}/release/${APP_BIN} /bin/server

# 6. App development image (optional compose.dev overlay)
FROM dev-base AS dev
COPY --from=tools-builder /usr/local/cargo/bin/bacon /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/cargo-make /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/cargo-nextest /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/sccache /usr/local/cargo/bin/
WORKDIR /workspace
CMD ["bacon", "run", "--headless"]

# 7. Tools image used by docker compose
FROM dev-base AS tools
COPY --from=tools-builder /usr/local/cargo/bin/cargo-make /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/cargo-nextest /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/cargo-deny /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/cargo-machete /usr/local/cargo/bin/
COPY --from=tools-builder /usr/local/cargo/bin/sccache /usr/local/cargo/bin/
WORKDIR /workspace
CMD ["bash"]

# 8. Runtime image
FROM gcr.io/distroless/cc-debian12:nonroot AS runtime
WORKDIR /app
COPY --from=builder /bin/server /app/server
EXPOSE 8080
ENTRYPOINT ["/app/server"]
