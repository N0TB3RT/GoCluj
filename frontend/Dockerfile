# Production image: static Vite build served by Caddy, which also reverse-
# proxies /api to the backend and obtains HTTPS certificates automatically.

FROM node:22-alpine AS build
WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Empty = same-origin /api requests, proxied by Caddy to the backend.
# Set a full URL (e.g. https://api.example.com) only for a split deployment.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

FROM caddy:2-alpine
COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile

EXPOSE 80 443
