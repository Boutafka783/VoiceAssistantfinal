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
# يفشل البناء مبكراً إن كُسرت الصياغة في أحد الملفين
RUN node --check index.js && node --check repo_agent.js && node --check code_agent.js && node --check billing_core.js && node --check license_restore.js

ENV NODE_ENV=production \
    PORT=10000 \
    HOME=/home/node

EXPOSE 10000

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["node", "index.js"]
