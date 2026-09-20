#!/usr/bin/env bash
# 호스트에 Node.js가 없어도 프론트엔드 작업을 할 수 있게 컨테이너로 npm을 실행한다.
# 파일 소유권이 root로 바뀌지 않도록 현재 사용자로 실행한다.
#
#   ./scripts/node.sh npm install
#   ./scripts/node.sh npm run build
#   ./scripts/node.sh npm run dev -- --host 0.0.0.0
set -euo pipefail

project_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
image="${NODE_IMAGE:-node:22-alpine}"
ports=()
if [[ "${NODE_PORTS:-}" != "" ]]; then
  for port in ${NODE_PORTS}; do ports+=(-p "127.0.0.1:${port}:${port}"); done
fi

exec docker run --rm -it \
  --user "$(id -u):$(id -g)" \
  -v "${project_dir}:/app" \
  -w /app/frontend \
  -e HOME=/tmp \
  -e npm_config_cache=/tmp/.npm \
  "${ports[@]}" \
  "${image}" "$@"
