FROM node:22-bookworm-slim AS builder
WORKDIR /src/frontend
ENV NEXT_TELEMETRY_DISABLED=1
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
COPY benchmarks/ ../benchmarks/
RUN npm run build
FROM node:22-bookworm-slim
WORKDIR /app
COPY --from=builder /src/frontend/.next/standalone ./
COPY --from=builder /src/frontend/.next/static ./.next/static
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
USER node
CMD ["sh","-c","HOSTNAME=0.0.0.0 node server.js"]
