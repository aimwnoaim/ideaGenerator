#!/bin/sh
set -eu
printf '{"apiBaseUrl":"%s"}\n' "${PUBLIC_API_BASE_URL:-/api}" > /usr/share/nginx/html/config.json
