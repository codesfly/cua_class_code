#!/usr/bin/env bash
# ops.sh —— 宿主机侧受控管理脚本（W13 桌面扩展容器环境）。
# 原则：调度脚本保持薄且严格失败传递；容器内均以非 root（1000:1000）与独立 .venv 执行。
set -euo pipefail

cd "$(dirname "$0")"

CONTAINER="${CUA_CONTAINER:-cua-assistant}"
COMPOSE_FILE="${CUA_COMPOSE_FILE:-docker-compose.prod.yml}"
VENV_DIR="/config/cua-venv"
APP_DIR="/cua-camp/assistant"
CMD="${1:-}"

usage() {
  echo "用法: ./ops.sh {up|down|setup|health|logs|run|smoke}" >&2
}

case "$CMD" in
  up)
    docker compose -f "$COMPOSE_FILE" up -d
    echo "已启动，桌面 https://localhost:3001（仅绑 127.0.0.1，首次点「继续前往」）"
    ;;
  down)
    docker compose -f "$COMPOSE_FILE" down
    ;;
  setup)
    # 在非 root 用户专用目录创建独立虚拟环境，严禁以 root 执行 --break-system-packages
    docker exec -u 1000:1000 "$CONTAINER" python3 -m venv "$VENV_DIR"
    if docker exec -u 1000:1000 "$CONTAINER" test -f "$APP_DIR/requirements.txt"; then
      docker exec -u 1000:1000 "$CONTAINER" "$VENV_DIR/bin/python" -m pip install -r "$APP_DIR/requirements.txt"
    fi
    echo "虚拟环境已准备就绪：$VENV_DIR"
    ;;
  health)
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$CONTAINER" 2>/dev/null || true)"
    if [[ -z "$status" ]]; then
      echo "容器不存在：$CONTAINER" >&2
      exit 1
    fi
    echo "$status"
    [[ "$status" == "healthy" ]] || exit 1
    ;;
  logs)
    docker compose -f "$COMPOSE_FILE" logs -f --tail 100
    ;;
  run)
    docker exec -u 1000:1000 "$CONTAINER" test -f "$APP_DIR/project.py"
    docker exec -u 1000:1000 "$CONTAINER" sh -eu -c '
      WORKDIR="/config/briefings/daily-run"
      if [ ! -f "$WORKDIR/item.json" ]; then
        "$1" "$2/project.py" --workdir "$WORKDIR" init
      fi
      exec timeout 1800 "$1" "$2/project.py" --workdir "$WORKDIR" workflow
    ' sh "$VENV_DIR/bin/python" "$APP_DIR"
    ;;
  smoke)
    docker exec -u 1000:1000 "$CONTAINER" test -f "$APP_DIR/project.py"
    docker exec -u 1000:1000 "$CONTAINER" sh -eu -c '
      WORKDIR="/config/briefings/smoke-run"
      if [ ! -f "$WORKDIR/item.json" ]; then
        "$1" "$2/project.py" --workdir "$WORKDIR" init
      fi
      exec timeout 300 "$1" "$2/project.py" --workdir "$WORKDIR" workflow
    ' sh "$VENV_DIR/bin/python" "$APP_DIR"
    ;;
  *)
    usage
    exit 1
    ;;
esac
