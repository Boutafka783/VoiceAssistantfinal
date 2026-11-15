# ══════════════════════════════════════════════════════════════════════════════
# Zevorix backend + arduino-cli (ESP32 compiler) — v2
#
# Architecture:
#   - Two unprivileged users:
#       app      (uid 1000) → runs Node.js server
#       compiler (uid 1001) → runs arduino-cli (via sudo, one command only)
#   - No user code ever runs as root; no env vars leak into the compiler.
#   - ESP32 core + libraries are installed at BUILD time (never at runtime).
#   - Server is NOT root; uses sudo only for /usr/local/bin/arduino-cli.
#
# Recommended deployment: build this image on GitHub Actions → push to GHCR
# → Render pulls the pre-built image (avoids the 15-min Render build limit).
# ══════════════════════════════════════════════════════════════════════════════

FROM node:22-bookworm-slim

# ── Build-time environment ────────────────────────────────────────────────────
ENV DEBIAN_FRONTEND=noninteractive \
    ARDUINO_BOARD_MANAGER_ADDITIONAL_URLS=https://espressif.github.io/arduino-esp32/package_esp32_index.json \
    ESP32_CORE_VERSION=3.1.1 \
    ESP32_COMPILE_UID=1001 \
    ESP32_COMPILE_GID=1001 \
    ARDUINO_DIRECTORIES_DATA=/opt/arduino/data \
    ARDUINO_DIRECTORIES_USER=/opt/arduino/user \
    ARDUINO_DIRECTORIES_DOWNLOADS=/opt/arduino/downloads

# ── 1) System packages ────────────────────────────────────────────────────────
#   python3  → ESP32 core build tools (partitions, image gen)
#   sudo     → privilege drop app → compiler (one command, no password)
#   curl/git/xz → arduino-cli install
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        python3 \
        curl \
        ca-certificates \
        git \
        xz-utils \
        sudo \
        tini \
 && rm -rf /var/lib/apt/lists/*

# ── 2) arduino-cli ────────────────────────────────────────────────────────────
RUN curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh \
        | BINDIR=/usr/local/bin sh \
 && arduino-cli version

# ── 3) Unprivileged users ─────────────────────────────────────────────────────
RUN useradd -m -u 1000 app \
 && useradd -m -u 1001 compiler \
 && mkdir -p /home/app /home/compiler \
 && chown -R app:app /home/app \
 && chown -R compiler:compiler /home/compiler

# ── 4) sudo rule: 'app' may run EXACTLY 'arduino-cli' as 'compiler' ───────────
#   Nothing else. No shell escape. No environment carry-over.
RUN echo 'app ALL=(compiler) NOPASSWD: /usr/local/bin/arduino-cli' \
        > /etc/sudoers.d/app-arduino \
 && chmod 0440 /etc/sudoers.d/app-arduino \
 && visudo -cf /etc/sudoers.d/app-arduino

# ── 5) Arduino directories (owned by compiler) ───────────────────────────────
RUN mkdir -p /opt/arduino/data /opt/arduino/user /opt/arduino/downloads \
 && chown -R compiler:compiler /opt/arduino

# ── 6) ESP32 core + libraries (installed ONCE at build time) ─────────────────
USER compiler
RUN arduino-cli config init --overwrite \
 && arduino-cli core update-index \
 && arduino-cli core install "esp32:esp32@${ESP32_CORE_VERSION}" \
 && arduino-cli lib install \
        "ArduinoJson" \
        "PubSubClient" \
        "Adafruit NeoPixel" \
        "DHT sensor library" \
        "Adafruit Unified Sensor" \
 && rm -rf /opt/arduino/downloads/*
USER root

# ── 7) Node.js application ────────────────────────────────────────────────────
WORKDIR /app

COPY --chown=app:app package.json package-lock.json* ./
RUN npm ci --omit=dev --no-audit --no-fund

COPY --chown=app:app . .

# ── 8) Runtime environment ────────────────────────────────────────────────────
ENV NODE_ENV=production \
    PORT=10000

EXPOSE 10000

# ── 9) Healthcheck ────────────────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:'+(process.env.PORT||10000)+'/',r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"

# ── 10) Runtime user: 'app' (NOT root) ────────────────────────────────────────
USER app

# tini as PID 1 → forwards signals correctly, reaps zombies from child compilers
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["node", "index.js"]