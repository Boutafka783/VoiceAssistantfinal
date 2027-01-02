# Light Zevorix server image (no arduino-cli): firmware compiling runs on GitHub Actions
# (needs GH_COMPILE_REPO / GH_COMPILE_TOKEN / GH_COMPILE_KEY / BASE_URL in the environment).
FROM node:22-bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends tini ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /app && chown node:node /app

USER node
WORKDIR /app

COPY --chown=node:node package.json ./
RUN npm install --omit=dev --no-audit --no-fund

COPY --chown=node:node index.js repo_agent.js code_agent.js billing_core.js license_restore.js intel.js ./
COPY --chown=node:node dev_server.js dev_agent.js dev_budget.js request_log.js dev_pipeline.js dev_review.js dev_dashboard.js ./
COPY --chown=node:node zv_browser.js zv_browser_guard.js zv_browser_extract.js zv_browser_js.js zv_browser_service.js ./
# يفشل البناء مبكراً إن كُسرت الصياغة في أحد الملفين
RUN node --check index.js && node --check repo_agent.js && node --check code_agent.js && node --check billing_core.js && node --check license_restore.js \
 && node --check dev_server.js && node --check dev_agent.js && node --check dev_budget.js && node --check request_log.js && node --check dev_pipeline.js && node --check dev_review.js && node --check dev_dashboard.js \
 && node --check zv_browser.js && node --check zv_browser_guard.js && node --check zv_browser_extract.js && node --check zv_browser_js.js && node --check zv_browser_service.js

ENV NODE_ENV=production \
    PORT=10000 \
    HOME=/home/node

EXPOSE 10000

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["node", "index.js"]
