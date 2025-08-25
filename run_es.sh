#!/usr/bin/env bash
set -euo pipefail

# Lightweight helper to start/stop/check the bundled Elasticsearch in this repo.
# Usage:
#   ./run_es.sh           # start ES in background (no hang)
#   ./run_es.sh stop      # stop ES
#   ./run_es.sh status    # quick status check

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ES_HOME="$ROOT/elasticsearch"
LOG_DIR="$ES_HOME/logs"
mkdir -p "$LOG_DIR"
PID_FILE="$ES_HOME/elastic.pid"

if [ "${1:-}" = "stop" ]; then
  if [ -f "$PID_FILE" ]; then
    pid=$(cat "$PID_FILE")
    echo "Stopping Elasticsearch pid $pid"
    kill -TERM "$pid" || true
    rm -f "$PID_FILE"
  else
    echo "No pid file found. Trying to pkill elasticsearch..."
    pkill -f elasticsearch || true
  fi
  exit 0
fi

if [ "${1:-}" = "status" ]; then
  if ss -lntp 2>/dev/null | grep -q ':9200'; then
    echo "Elasticsearch appears to be listening on 9200"
  else
    echo "Elasticsearch not listening on 9200"
  fi
  if [ -f "$PID_FILE" ]; then
    echo "pidfile: $PID_FILE -> $(cat $PID_FILE)"
  fi
  exit 0
fi

if [ -f "$PID_FILE" ]; then
  oldpid=$(cat "$PID_FILE")
  if kill -0 "$oldpid" >/dev/null 2>&1; then
    echo "Elasticsearch already running (pid $oldpid)"
    exit 0
  else
    echo "Removing stale pid file"
    rm -f "$PID_FILE"
  fi
fi

export ES_JAVA_OPTS="${ES_JAVA_OPTS:-'-Xms512m -Xmx512m'}"
echo "Starting Elasticsearch with ES_JAVA_OPTS=$ES_JAVA_OPTS"
nohup "$ES_HOME/bin/elasticsearch" > "$LOG_DIR/elasticsearch.out" 2>&1 &

es_pid=$!
echo "$es_pid" > "$PID_FILE"
echo "Elasticsearch started (pid $es_pid), logs at $LOG_DIR/elasticsearch.out"
echo "To stop: $0 stop"
