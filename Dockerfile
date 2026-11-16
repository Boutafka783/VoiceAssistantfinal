# ══════════════════════════════════════════════════════════════════════════════
# Zevorix backend + arduino-cli (multi-board firmware compiler) — v3
#
# Boards: ESP32 family (esp32:esp32), Arduino Uno/Nano (arduino:avr), ESP8266,
#         STM32 Blue Pill, Raspberry Pi Pico (rp2040).
#
# Security model (matches index.js):
#   - The Node server runs as root ONLY so it can start arduino-cli as the
#     unprivileged user 'compiler' (uid 1001) with a clean environment.
#   - User code is compiled by 'compiler': it cannot read /proc/1/environ or
#     any server secret. If the server is ever not root while ESP32_COMPILE_UID
#     is set, index.js refuses to compile (fail closed).
#   - Cores + libraries are installed at BUILD time, never at runtime.
#
# Trim the image: build with  --build-arg INSTALL_ESP8266=0  (same for STM32 / RP2040).
# Boards whose core is missing are hidden automatically (GET /api/esp32/boards).
#
# Recommended deployment: build on GitHub Actions → push to GHCR → Render pulls
# the pre-built image (avoids the 15-min Render build limit).
# ══════════════════════════════════════════════════════════════════════════════

FROM node:22-bookworm-slim

ARG INSTALL_ESP8266=1
ARG INSTALL_STM32=1
ARG INSTALL_RP2040=1
# Empty = latest. ESP32/AVR/ESP8266 are pinned for reproducible builds.
ARG ESP32_CORE_VERSION=3.1.1
ARG AVR_CORE_VERSION=1.8.6
ARG ESP8266_CORE_VERSION=3.1.2
ARG STM32_CORE_VERSION=
ARG RP2040_CORE_VERSION=
ARG BOARD_URLS=https://espressif.github.io/arduino-esp32/package_esp32_index.json,https://arduino.esp8266.com/stable/package_esp8266com_index.json,https://github.com/stm32duino/BoardManagerFiles/raw/main/package_stmicroelectronics_index.json,https://github.com/earlephilhower/arduino-pico/releases/download/global/package_rp2040_index.json

# ── Build-time + runtime environment ──────────────────────────────────────────
ENV DEBIAN_FRONTEND=noninteractive \
    ESP32_COMPILE_UID=1001 \
    ESP32_COMPILE_GID=1001 \
    ESP32_COMPILE_HOME=/home/compiler \
    ARDUINO_DIRECTORIES_DATA=/opt/arduino/data \
    ARDUINO_DIRECTORIES_USER=/opt/arduino/user \
    ARDUINO_DIRECTORIES_DOWNLOADS=/opt/arduino/downloads \
    ARDUINO_BUILD_CACHE=/opt/arduino/cache

# ── 1) System packages ────────────────────────────────────────────────────────
#   python3  → core build tools (partitions, image gen, uf2)
#   curl/git/xz → arduino-cli install and core downloads
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        python3 \
        curl \
        ca-certificates \
        git \
        xz-utils \
        tini \
 && rm -rf /var/lib/apt/lists/*

# ── 2) arduino-cli ────────────────────────────────────────────────────────────
RUN curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh \
        | BINDIR=/usr/local/bin sh \
 && arduino-cli version

# ── 3) Unprivileged compiler user ─────────────────────────────────────────────
RUN useradd -m -u 1001 compiler \
 && mkdir -p /home/compiler \
 && chown -R compiler:compiler /home/compiler

# ── 4) Arduino directories (owned by compiler) ───────────────────────────────
RUN mkdir -p /opt/arduino/data /opt/arduino/user /opt/arduino/downloads /opt/arduino/cache \
 && chown -R compiler:compiler /opt/arduino

# ── 5) Cores + libraries (installed ONCE at build time) ──────────────────────
USER compiler
RUN set -e; \
    arduino-cli config init --overwrite; \
    arduino-cli core update-index --additional-urls "$BOARD_URLS"; \
    arduino-cli core install "esp32:esp32${ESP32_CORE_VERSION:+@$ESP32_CORE_VERSION}" --additional-urls "$BOARD_URLS"; \
    arduino-cli core install "arduino:avr${AVR_CORE_VERSION:+@$AVR_CORE_VERSION}" --additional-urls "$BOARD_URLS"; \
    if [ "$INSTALL_ESP8266" = "1" ]; then \
        arduino-cli core install "esp8266:esp8266${ESP8266_CORE_VERSION:+@$ESP8266_CORE_VERSION}" --additional-urls "$BOARD_URLS"; \
    fi; \
    if [ "$INSTALL_STM32" = "1" ]; then \
        arduino-cli core install "STMicroelectronics:stm32${STM32_CORE_VERSION:+@$STM32_CORE_VERSION}" --additional-urls "$BOARD_URLS"; \
    fi; \
    if [ "$INSTALL_RP2040" = "1" ]; then \
        arduino-cli core install "rp2040:rp2040${RP2040_CORE_VERSION:+@$RP2040_CORE_VERSION}" --additional-urls "$BOARD_URLS"; \
    fi; \
    for lib in "ArduinoJson" "PubSubClient" "Adafruit NeoPixel" "DHT sensor library" "Adafruit Unified Sensor" \
               "Adafruit BusIO" "Adafruit GFX Library" "Adafruit SSD1306" "OneWire" "DallasTemperature" \
               "LiquidCrystal I2C" "ESP32Servo"; do \
        arduino-cli lib install "$lib" || echo "WARNING: could not install library: $lib"; \
    done; \
    rm -rf /opt/arduino/downloads/*

# ── 6) Warm-up compile: fills the shared build cache so real compiles are fast ─
#   Failures are tolerated (a board that fails here simply starts cold).
RUN mkdir -p /tmp/warm/sketch \
 && printf 'void setup() {}\nvoid loop() {}\n' > /tmp/warm/sketch/sketch.ino \
 && FQBNS="esp32:esp32:esp32 arduino:avr:uno" \
 && if [ "$INSTALL_ESP8266" = "1" ]; then FQBNS="$FQBNS esp8266:esp8266:nodemcuv2"; fi \
 && if [ "$INSTALL_STM32" = "1" ]; then FQBNS="$FQBNS STMicroelectronics:stm32:GenF1:pnum=BLUEPILL_F103C8"; fi \
 && if [ "$INSTALL_RP2040" = "1" ]; then FQBNS="$FQBNS rp2040:rp2040:rpipico"; fi \
 && for f in $FQBNS; do \
        arduino-cli compile --no-color --fqbn "$f" --warnings none \
            --build-path /tmp/warm/build --build-cache-path "$ARDUINO_BUILD_CACHE" \
            --output-dir /tmp/warm/out /tmp/warm/sketch >/dev/null 2>&1 \
        && echo "warm-up OK: $f" || echo "warm-up skipped: $f"; \
        rm -rf /tmp/warm/build /tmp/warm/out; \
    done; \
    rm -rf /tmp/warm
USER root

# ── 7) Node.js application ────────────────────────────────────────────────────
WORKDIR /app

COPY package.json package-lock.json* ./
# npm ci needs a lockfile; fall back to npm install when the repo has none
RUN if [ -f package-lock.json ]; then npm ci --omit=dev --no-audit --no-fund; \
    else npm install --omit=dev --no-audit --no-fund; fi

COPY . .

# ── 8) Runtime environment ────────────────────────────────────────────────────
ENV NODE_ENV=production \
    PORT=10000

EXPOSE 10000

# ── 9) Healthcheck ────────────────────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:'+(process.env.PORT||10000)+'/',r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"

# ── 10) Runtime user: root (see the security model at the top) ────────────────
# tini as PID 1 → forwards signals correctly, reaps zombies from child compilers
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["node", "index.js"]
