# The website. The Dockerfile of the backend is backend/Dockerfile.
FROM node:22-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 STANDALONE_BUILD=1
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Next.js puts NEXT_PUBLIC_ values into the pages during the build.
ARG NEXT_PUBLIC_ELEVENLABS_AGENT_ID=""
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
