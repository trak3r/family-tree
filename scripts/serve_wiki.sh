#!/usr/bin/env bash
# Preview the family wiki with Quartz from this repository.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
QUARTZ_DIR="$ROOT/.quartz"
QUARTZ_REPO="https://github.com/jackyzha0/quartz.git"
QUARTZ_REF="${QUARTZ_REF:-v5.6.0}"

# Native file watches can fail with EMFILE when several Node servers are already running.
export CHOKIDAR_USEPOLLING="${CHOKIDAR_USEPOLLING:-true}"

port_in_use() {
  lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
}

next_free_port() {
  local port="$1"
  while port_in_use "$port"; do
    port=$((port + 1))
  done
  printf '%s' "$port"
}

has_flag() {
  local flag="$1"
  shift
  local arg
  for arg in "$@"; do
    case "$arg" in
      "$flag"|"$flag"=*) return 0 ;;
    esac
  done
  return 1
}

if [ ! -d "$QUARTZ_DIR/.git" ]; then
  echo "Cloning Quartz $QUARTZ_REF into .quartz/"
  rm -rf "$QUARTZ_DIR"
  git clone --depth 1 --branch "$QUARTZ_REF" "$QUARTZ_REPO" "$QUARTZ_DIR"
fi

if [ ! -d "$QUARTZ_DIR/node_modules" ]; then
  echo "Installing Quartz dependencies"
  (cd "$QUARTZ_DIR" && npm ci --no-audit --no-fund)
fi

mkdir -p "$QUARTZ_DIR/quartz/static" "$QUARTZ_DIR/quartz/styles"
cp -R "$ROOT/quartz/static/." "$QUARTZ_DIR/quartz/static/"
cp "$ROOT/quartz/styles/custom.scss" "$QUARTZ_DIR/quartz/styles/custom.scss"
cp "$ROOT/quartz.config.yaml" "$QUARTZ_DIR/quartz.config.yaml"

echo "Installing Quartz plugins"
(cd "$QUARTZ_DIR" && npx quartz plugin install --from-config)

serve_args=(build --serve --directory "$ROOT/content")
if ! has_flag --port "$@"; then
  port="$(next_free_port 8080)"
  serve_args+=(--port "$port")
  if [ "$port" != 8080 ]; then
    echo "Port 8080 is in use; serving on $port"
  fi
fi
if ! has_flag --wsPort "$@"; then
  ws_port="$(next_free_port 3001)"
  serve_args+=(--wsPort "$ws_port")
fi

cd "$QUARTZ_DIR"
exec npx quartz "${serve_args[@]}" "$@"
