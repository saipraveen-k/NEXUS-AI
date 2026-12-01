# syntax=docker/dockerfile:1.7
# NEXUS AI web — production image (build context: repository root)

FROM node:22-alpine AS base
RUN npm install -g pnpm@12.25.1
WORKDIR /repo

FROM base AS deps
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared-types/package.json packages/shared-types/
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --filter @nexus/web...

FROM deps AS builder
COPY apps/web apps/web
COPY packages/shared-types packages/shared-types
ENV NEXT_TELEMETRY_DISABLED=1
RUN pnpm --filter @nexus/web build

FROM node:22-alpine AS runtime
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S nexus && adduser -S nexus -G nexus
WORKDIR /app
COPY --from=builder --chown=nexus:nexus /repo/apps/web/.next/standalone ./
COPY --from=builder --chown=nexus:nexus /repo/apps/web/.next/static ./apps/web/.next/static
USER nexus
EXPOSE 3000
CMD ["node", "apps/web/server.js"]
