FROM node:22.23.4-alpine3.24 AS build
WORKDIR /ui
COPY services/ui/package.json services/ui/package-lock.json ./
RUN npm ci
COPY services/ui/ ./
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.31.7-alpine3.24
USER root
RUN apk add --no-cache brotli-libs=1.2.1-r0
COPY services/ui/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /ui/dist /usr/share/nginx/html
COPY services/ui/docker-entrypoint.d/40-config.sh /docker-entrypoint.d/40-config.sh
USER root
RUN chmod -R a+rX /usr/share/nginx/html /docker-entrypoint.d/40-config.sh && chown -R nginx:nginx /usr/share/nginx/html
USER nginx
EXPOSE 8080
