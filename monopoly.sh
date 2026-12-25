#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$ROOT_DIR/monopoly-backend"
FRONTEND_DIR="$ROOT_DIR/monopoly-frontend"
RUN_DIR="$ROOT_DIR/.monopoly-run"
LOG_DIR="$ROOT_DIR/logs"

DEFAULT_BACKEND_PORT="${BACKEND_PORT:-8000}"
DEFAULT_FRONTEND_PORT="${FRONTEND_PORT:-5173}"
HOST_IP="${HOST_IP:-}"

usage() {
  cat <<'EOF'
Usage: ./monopoly.sh [command] [options]

Commands:
  start      Discover LAN IP, resolve port clashes, and start backend + frontend (default)
  stop       Stop running backend and frontend processes
  restart    Stop running processes and start them again
  status     Show running processes, ports, and URLs
  logs       Tail logs (optional: backend | frontend)
  help       Show this help message

Options (for start / restart):
  --backend-port PORT    Preferred backend port (default: 8000)
  --frontend-port PORT   Preferred frontend port (default: 5173)
  --host IP              Override auto-detected LAN IP address
EOF
}

detect_lan_ip() {
  if [ -n "$HOST_IP" ]; then
    echo "$HOST_IP"
    return 0
  fi

  local ip=""
  local os_name
  os_name="$(uname -s)"

  if [ "$os_name" = "Darwin" ]; then
    local iface
    iface="$(route -n get default 2>/dev/null | awk '/interface:/{print $2; exit}' || true)"
    if [ -n "$iface" ]; then
      ip="$(ipconfig getifaddr "$iface" 2>/dev/null || true)"
    fi
    if [ -z "$ip" ]; then
      ip="$(ipconfig getifaddr en0 2>/dev/null || true)"
    fi
    if [ -z "$ip" ]; then
      ip="$(ipconfig getifaddr en1 2>/dev/null || true)"
    fi
  else
    if command -v ip >/dev/null 2>&1; then
      ip="$(ip route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}' || true)"
    fi
  fi

  if [ -z "$ip" ] && command -v python3 >/dev/null 2>&1; then
    ip="$(python3 -c "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('1.1.1.1', 80)); print(s.getsockname()[0]); s.close()" 2>/dev/null || true)"
  fi

  if [ -z "$ip" ]; then
    echo "Warning: Could not detect LAN IP address; falling back to 127.0.0.1" >&2
    ip="127.0.0.1"
  fi

  echo "$ip"
}

is_port_in_use() {
  local port="$1"

  if command -v lsof >/dev/null 2>&1; then
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      return 0
    fi
  fi

  if command -v python3 >/dev/null 2>&1; then
    if python3 - "$port" <<'PY'
import socket
import sys

port = int(sys.argv[1])

for family, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
    try:
        s = socket.socket(family, socket.SOCK_STREAM)
        s.settimeout(0.2)
        if s.connect_ex((addr, port)) == 0:
            s.close()
            sys.exit(0)
        s.close()
    except OSError:
        pass

try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("0.0.0.0", port))
    s.close()
    sys.exit(1)
except OSError:
    sys.exit(0)
PY
    then
      return 0
    fi
    return 1
  fi

  return 1
}

find_free_port() {
  local start_port="$1"
  local avoid_port="${2:-}"
  local label="$3"
  local port="$start_port"
  local max_port=$((start_port + 100))

  while [ "$port" -le "$max_port" ]; do
    if [ "$port" != "$avoid_port" ] && ! is_port_in_use "$port"; then
      if [ "$port" != "$start_port" ]; then
        echo "Note: $label port $start_port is in use; selected port $port instead." >&2
      fi
      echo "$port"
      return 0
    fi
    port=$((port + 1))
  done

  echo "Error: Could not find a free $label port in range $start_port-$max_port." >&2
  return 1
}

is_pid_running() {
  local pid="$1"
  [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null
}

is_service_pid() {
  local service="$1"
  local pid="$2"
  if ! is_pid_running "$pid"; then
    return 1
  fi
  local cmdline
  cmdline="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  if [ -z "$cmdline" ]; then
    return 1
  fi
  if [ "$service" = "backend" ]; then
    printf '%s\n' "$cmdline" | grep -Eq '(fastapi[[:space:]]+(dev|run)[[:space:]]+([^[:space:]]*/)?app/main\.py|uvicorn.*app\.main:app)'
  else
    if printf '%s\n' "$cmdline" | grep -Eq '(npm.*run[[:space:]]+dev|/node_modules/\.bin/vite|vite/bin/vite\.js)'; then
      return 0
    fi
    printf '%s\n' "$cmdline" | grep -Eq '(^|/)npm([[:space:]]|$)' && pid_in_dir "$pid" "$FRONTEND_DIR"
  fi
}

read_tracked_pid() {
  local service="$1"
  local pid_file="$RUN_DIR/${service}.pid"
  if [ ! -f "$pid_file" ]; then
    return 1
  fi
  local pid
  pid="$(cat "$pid_file" 2>/dev/null || true)"
  if is_service_pid "$service" "$pid"; then
    echo "$pid"
    return 0
  fi
  rm -f "$pid_file" "$RUN_DIR/${service}.port" "$RUN_DIR/${service}.api_url"
  return 1
}

read_tracked_port() {
  local service="$1"
  local port_file="$RUN_DIR/${service}.port"
  if [ -f "$port_file" ]; then
    cat "$port_file" 2>/dev/null || true
  fi
}

pid_in_dir() {
  local pid="$1"
  local target_dir="$2"
  local cwd=""
  if command -v lsof >/dev/null 2>&1; then
    cwd="$(lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -n 1 || true)"
  elif [ -L "/proc/$pid/cwd" ]; then
    cwd="$(readlink "/proc/$pid/cwd" 2>/dev/null || true)"
  fi
  [ "$cwd" = "$target_dir" ]
}

find_untracked_pids() {
  local service="$1"
  local tracked_pid="${2:-}"
  local match_dir

  if [ "$service" = "backend" ]; then
    match_dir="$BACKEND_DIR"
  else
    match_dir="$FRONTEND_DIR"
  fi

  local ignore_pids=" $$ "
  if [ -n "$tracked_pid" ]; then
    ignore_pids="${ignore_pids}${tracked_pid} "
    local desc
    for desc in $(collect_descendants "$tracked_pid"); do
      ignore_pids="${ignore_pids}${desc} "
    done
  fi

  local candidates
  candidates="$(ps -eo pid=,args= 2>/dev/null | \
    SERVICE="$service" IGNORE_PIDS="$ignore_pids" awk '
      BEGIN {
        svc = ENVIRON["SERVICE"]
        ign = ENVIRON["IGNORE_PIDS"]
      }
      {
        pid = $1
        if (index(ign, " " pid " ") > 0) next
        line = $0
        sub(/^[[:space:]]*[0-9]+[[:space:]]+/, "", line)
        if (svc == "backend") {
          if (line ~ /^(.*\/)?(python[0-9.]*|poetry|fastapi|uvicorn)[[:space:]]/ &&
              line ~ /(fastapi[[:space:]]+(dev|run)[[:space:]]+([^[:space:]]*\/)?app\/main\.py|uvicorn.*app\.main:app)/) {
            print pid
          }
        } else {
          if (line ~ /^(.*\/)?(node|npm|vite)[[:space:]]/ &&
              line ~ /(\/node_modules\/\.bin\/vite|vite\/bin\/vite\.js|npm.*run[[:space:]]+dev)/) {
            print pid
          }
        }
      }
    ' || true)"

  local cpid cmdline
  for cpid in $candidates; do
    cmdline="$(ps -p "$cpid" -o args= 2>/dev/null || true)"
    case "$cmdline" in
      *"$match_dir"*)
        echo "$cpid"
        ;;
      *)
        if pid_in_dir "$cpid" "$match_dir"; then
          echo "$cpid"
        fi
        ;;
    esac
  done
}

collect_descendants() {
  local parent="$1"
  local children
  children="$(pgrep -P "$parent" 2>/dev/null || true)"
  if [ -n "$children" ]; then
    local child
    for child in $children; do
      collect_descendants "$child"
      echo "$child"
    done
  fi
}

kill_tree() {
  local root_pid="$1"
  if ! is_pid_running "$root_pid"; then
    return 0
  fi

  local pids
  pids="$(collect_descendants "$root_pid") $root_pid"

  local p
  for p in $pids; do
    kill -TERM "$p" 2>/dev/null || true
  done

  local i=0
  while [ "$i" -lt 25 ]; do
    local alive=0
    for p in $pids; do
      if is_pid_running "$p"; then
        alive=1
        break
      fi
    done
    if [ "$alive" -eq 0 ]; then
      return 0
    fi
    sleep 0.2
    i=$((i + 1))
  done

  for p in $pids; do
    if is_pid_running "$p"; then
      kill -KILL "$p" 2>/dev/null || true
    fi
  done
}

wait_for_http() {
  local url="$1"
  local pid="$2"
  local label="$3"
  local log_file="$4"
  local timeout_secs="${5:-20}"
  local attempts=$((timeout_secs * 2))
  local i=0

  while [ "$i" -lt "$attempts" ]; do
    if ! is_pid_running "$pid"; then
      echo "Error: $label exited unexpectedly. Recent logs ($log_file):" >&2
      tail -n 25 "$log_file" >&2 || true
      return 1
    fi

    if command -v curl >/dev/null 2>&1; then
      if curl -fsS --max-time 1 "$url" >/dev/null 2>&1; then
        return 0
      fi
    elif command -v python3 >/dev/null 2>&1; then
      if python3 -c "import urllib.request; urllib.request.urlopen('$url', timeout=1)" >/dev/null 2>&1; then
        return 0
      fi
    fi

    sleep 0.5
    i=$((i + 1))
  done

  echo "Error: Timed out waiting for $label at $url. Recent logs ($log_file):" >&2
  tail -n 25 "$log_file" >&2 || true
  return 1
}

print_summary() {
  local host_ip="$1"
  local backend_pid="$2"
  local backend_port="$3"
  local frontend_pid="$4"
  local frontend_port="$5"

  echo ""
  echo "Monopoly Cash Manager is running:"
  echo "  Backend  (PID $backend_pid, port $backend_port):"
  echo "    Local:   http://localhost:${backend_port}"
  echo "    Network: http://${host_ip}:${backend_port}"
  echo "  Frontend (PID $frontend_pid, port $frontend_port):"
  echo "    Local:   http://localhost:${frontend_port}"
  echo "    Network: http://${host_ip}:${frontend_port}"
  echo ""
  echo "Logs:    $LOG_DIR/backend.log, $LOG_DIR/frontend.log"
  echo "Manage:  ./monopoly.sh status | ./monopoly.sh logs | ./monopoly.sh stop"
}

cmd_start() {
  local preferred_backend_port="$DEFAULT_BACKEND_PORT"
  local preferred_frontend_port="$DEFAULT_FRONTEND_PORT"
  local frontend_port_explicit=0
  if [ -n "${FRONTEND_PORT:-}" ]; then
    frontend_port_explicit=1
  fi

  while [ $# -gt 0 ]; do
    case "$1" in
      --backend-port)
        preferred_backend_port="${2:-}"
        shift 2
        ;;
      --frontend-port)
        preferred_frontend_port="${2:-}"
        frontend_port_explicit=1
        shift 2
        ;;
      --host)
        HOST_IP="${2:-}"
        shift 2
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        echo "Unknown option: $1" >&2
        usage
        exit 1
        ;;
    esac
  done

  mkdir -p "$RUN_DIR" "$LOG_DIR"

  local existing_backend_pid=""
  local existing_frontend_pid=""
  existing_backend_pid="$(read_tracked_pid backend || true)"
  existing_frontend_pid="$(read_tracked_pid frontend || true)"

  if [ -n "$existing_backend_pid" ] && [ -n "$existing_frontend_pid" ]; then
    local saved_ip saved_bport saved_fport
    saved_ip="$(cat "$RUN_DIR/host_ip" 2>/dev/null || detect_lan_ip)"
    saved_bport="$(read_tracked_port backend)"
    saved_fport="$(read_tracked_port frontend)"
    echo "Monopoly Cash Manager is already running (use './monopoly.sh restart' to restart)."
    print_summary "$saved_ip" "$existing_backend_pid" "$saved_bport" "$existing_frontend_pid" "$saved_fport"
    return 0
  fi

  local host_ip
  host_ip="$(detect_lan_ip)"
  echo "$host_ip" > "$RUN_DIR/host_ip"
  echo "Detected LAN IP: $host_ip"

  local backend_pid="$existing_backend_pid"
  local backend_port=""
  local started_backend_now=0

  if [ -n "$backend_pid" ]; then
    backend_port="$(read_tracked_port backend)"
    echo "Backend is already running (PID $backend_pid, port $backend_port)."
  else
    local untracked_backend
    untracked_backend="$(find_untracked_pids backend)"
    if [ -n "$untracked_backend" ]; then
      echo "Error: An untracked backend process is already running (PID: $untracked_backend)." >&2
      echo "Running two backends against the same game_state.json can overwrite saved moves." >&2
      echo "Run './monopoly.sh stop' (or './monopoly.sh restart') first." >&2
      return 1
    fi

    if ! command -v poetry >/dev/null 2>&1; then
      echo "Error: 'poetry' not found in PATH. Install Poetry (e.g. 'brew install poetry') first." >&2
      return 1
    fi

    if ! (cd "$BACKEND_DIR" && poetry env info --path >/dev/null 2>&1); then
      echo "Installing backend dependencies with poetry..."
      (cd "$BACKEND_DIR" && poetry install)
    fi

    backend_port="$(find_free_port "$preferred_backend_port" "" "Backend")"
    echo "Starting backend on 0.0.0.0:${backend_port}..."
    (
      cd "$BACKEND_DIR"
      nohup poetry run fastapi dev app/main.py --host 0.0.0.0 --port "$backend_port" \
        > "$LOG_DIR/backend.log" 2>&1 < /dev/null &
      echo $! > "$RUN_DIR/backend.pid"
    )
    backend_pid="$(cat "$RUN_DIR/backend.pid")"
    echo "$backend_port" > "$RUN_DIR/backend.port"
    started_backend_now=1

    if ! wait_for_http "http://127.0.0.1:${backend_port}/healthz" "$backend_pid" "Backend" "$LOG_DIR/backend.log" 25; then
      kill_tree "$backend_pid"
      rm -f "$RUN_DIR/backend.pid" "$RUN_DIR/backend.port"
      return 1
    fi
  fi

  local frontend_pid="$existing_frontend_pid"
  local frontend_port=""
  local api_url="http://${host_ip}:${backend_port}"

  if [ -n "$frontend_pid" ]; then
    local saved_api_url
    saved_api_url="$(cat "$RUN_DIR/frontend.api_url" 2>/dev/null || true)"
    if [ "$saved_api_url" != "$api_url" ]; then
      if [ "$frontend_port_explicit" -eq 0 ]; then
        local old_frontend_port
        old_frontend_port="$(read_tracked_port frontend)"
        if [ -n "$old_frontend_port" ]; then
          preferred_frontend_port="$old_frontend_port"
        fi
      fi
      echo "Restarting frontend so VITE_API_URL updates to ${api_url}..."
      kill_tree "$frontend_pid"
      rm -f "$RUN_DIR/frontend.pid" "$RUN_DIR/frontend.port" "$RUN_DIR/frontend.api_url"
      frontend_pid=""
    else
      frontend_port="$(read_tracked_port frontend)"
      echo "Frontend is already running (PID $frontend_pid, port $frontend_port)."
    fi
  fi

  if [ -z "$frontend_pid" ]; then
    if ! command -v npm >/dev/null 2>&1; then
      echo "Error: 'npm' not found in PATH. Install Node.js 18+ first." >&2
      if [ "$started_backend_now" -eq 1 ]; then
        kill_tree "$backend_pid"
        rm -f "$RUN_DIR/backend.pid" "$RUN_DIR/backend.port"
      fi
      return 1
    fi

    if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
      echo "Installing frontend dependencies with npm..."
      (cd "$FRONTEND_DIR" && npm install)
    fi

    frontend_port="$(find_free_port "$preferred_frontend_port" "$backend_port" "Frontend")"
    echo "Starting frontend on 0.0.0.0:${frontend_port} (VITE_API_URL=${api_url})..."
    (
      cd "$FRONTEND_DIR"
      nohup env VITE_API_URL="$api_url" npm run dev -- --host 0.0.0.0 --port "$frontend_port" --strictPort \
        > "$LOG_DIR/frontend.log" 2>&1 < /dev/null &
      echo $! > "$RUN_DIR/frontend.pid"
    )
    frontend_pid="$(cat "$RUN_DIR/frontend.pid")"
    echo "$frontend_port" > "$RUN_DIR/frontend.port"
    echo "$api_url" > "$RUN_DIR/frontend.api_url"

    if ! wait_for_http "http://127.0.0.1:${frontend_port}" "$frontend_pid" "Frontend" "$LOG_DIR/frontend.log" 25; then
      kill_tree "$frontend_pid"
      rm -f "$RUN_DIR/frontend.pid" "$RUN_DIR/frontend.port" "$RUN_DIR/frontend.api_url"
      if [ "$started_backend_now" -eq 1 ]; then
        kill_tree "$backend_pid"
        rm -f "$RUN_DIR/backend.pid" "$RUN_DIR/backend.port"
      fi
      return 1
    fi
  fi

  print_summary "$host_ip" "$backend_pid" "$backend_port" "$frontend_pid" "$frontend_port"
}

stop_service() {
  local service="$1"
  local stopped_any=0

  local pid
  pid="$(read_tracked_pid "$service" || true)"
  if [ -n "$pid" ]; then
    echo "Stopping $service (PID $pid)..."
    kill_tree "$pid"
    stopped_any=1
  fi
  rm -f "$RUN_DIR/${service}.pid" "$RUN_DIR/${service}.port" "$RUN_DIR/${service}.api_url"

  local untracked
  untracked="$(find_untracked_pids "$service" "$pid")"
  if [ -n "$untracked" ]; then
    local upid
    for upid in $untracked; do
      if is_pid_running "$upid"; then
        echo "Stopping untracked $service process (PID $upid)..."
        kill_tree "$upid"
        stopped_any=1
      fi
    done
  fi

  if [ "$stopped_any" -eq 0 ]; then
    echo "$service is not running."
  fi
}

cmd_stop() {
  stop_service frontend
  stop_service backend
  rm -f "$RUN_DIR/host_ip"
}

cmd_status() {
  local host_ip
  host_ip="$(cat "$RUN_DIR/host_ip" 2>/dev/null || detect_lan_ip)"

  local bpid fpid bport fport
  bpid="$(read_tracked_pid backend || true)"
  fpid="$(read_tracked_pid frontend || true)"
  bport="$(read_tracked_port backend)"
  fport="$(read_tracked_port frontend)"

  if [ -n "$bpid" ]; then
    echo "Backend:  RUNNING (PID $bpid, port ${bport:-unknown})"
    if [ -n "$bport" ]; then
      echo "          Local:   http://localhost:${bport}"
      echo "          Network: http://${host_ip}:${bport}"
    fi
  else
    echo "Backend:  STOPPED"
  fi

  if [ -n "$fpid" ]; then
    echo "Frontend: RUNNING (PID $fpid, port ${fport:-unknown})"
    if [ -n "$fport" ]; then
      echo "          Local:   http://localhost:${fport}"
      echo "          Network: http://${host_ip}:${fport}"
    fi
  else
    echo "Frontend: STOPPED"
  fi

  local ub uf
  ub="$(find_untracked_pids backend "$bpid")"
  uf="$(find_untracked_pids frontend "$fpid")"
  if [ -n "$ub" ]; then
    echo "Note:     Untracked backend PID(s) detected: $ub (run './monopoly.sh stop' to stop)"
  fi
  if [ -n "$uf" ]; then
    echo "Note:     Untracked frontend PID(s) detected: $uf (run './monopoly.sh stop' to stop)"
  fi
}

cmd_logs() {
  local target="${1:-all}"
  case "$target" in
    backend)
      tail -n 50 -f "$LOG_DIR/backend.log"
      ;;
    frontend)
      tail -n 50 -f "$LOG_DIR/frontend.log"
      ;;
    all)
      tail -n 30 -f "$LOG_DIR/backend.log" "$LOG_DIR/frontend.log"
      ;;
    *)
      echo "Unknown log target: $target (use 'backend', 'frontend', or omit for both)" >&2
      exit 1
      ;;
  esac
}

main() {
  local cmd="${1:-start}"
  if [ $# -gt 0 ]; then
    shift
  fi

  case "$cmd" in
    start)
      cmd_start "$@"
      ;;
    stop)
      cmd_stop
      ;;
    restart)
      cmd_stop
      cmd_start "$@"
      ;;
    status)
      cmd_status
      ;;
    logs)
      cmd_logs "$@"
      ;;
    help|-h|--help)
      usage
      ;;
    *)
      echo "Unknown command: $cmd" >&2
      usage
      exit 1
      ;;
  esac
}

main "$@"
