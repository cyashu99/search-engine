#!/usr/bin/env bash
set -euo pipefail

# Simple installer: create a Python virtualenv at .venv and install an Elasticsearch
# server distribution under .venv/elasticsearch. This is a convenience helper only.

VENV_DIR="${VENV_DIR:-.venv}"
ES_VERSION="${ES_VERSION:-8.9.0}"
ES_DIST_NAME="elasticsearch-${ES_VERSION}-linux-x86_64"
ES_TGZ_URL="https://artifacts.elastic.co/downloads/elasticsearch/${ES_DIST_NAME}.tar.gz"
ES_TARGET_DIR="$VENV_DIR/elasticsearch"
TMP_TGZ="/tmp/${ES_DIST_NAME}.tar.gz"

if [ ! -d "$VENV_DIR" ]; then
  echo "Virtualenv '$VENV_DIR' not found. Create it first, for example: python3 -m venv $VENV_DIR" >&2
  exit 1
fi
echo "Using existing virtualenv at $VENV_DIR"

echo "Activating virtualenv and installing python client into it"
# shellcheck source=/dev/null
source "$VENV_DIR/bin/activate"
pip install --upgrade pip >/dev/null
pip install elasticsearch==${ES_VERSION} >/dev/null || true

if [ -d "$ES_TARGET_DIR" ]; then
  echo "Elasticsearch already extracted at $ES_TARGET_DIR"
else
  echo "Downloading Elasticsearch $ES_VERSION from $ES_TGZ_URL"
  if command -v curl >/dev/null 2>&1; then
    curl -L "$ES_TGZ_URL" -o "$TMP_TGZ"
  elif command -v wget >/dev/null 2>&1; then
    wget -O "$TMP_TGZ" "$ES_TGZ_URL"
  else
    echo "Need curl or wget to download Elasticsearch" >&2
    exit 1
  fi

  mkdir -p "$VENV_DIR"
  tar -xzf "$TMP_TGZ" -C "$VENV_DIR"
  mv "$VENV_DIR/$ES_DIST_NAME" "$ES_TARGET_DIR"
  rm -f "$TMP_TGZ"
  echo "Extracted to $ES_TARGET_DIR"
fi

# If repo contains a bundled JDK at ./elasticsearch/jdk, prefer linking it for the extracted ES
if [ -d "elasticsearch/jdk" ] && [ ! -d "$ES_TARGET_DIR/jdk" ]; then
  ln -s "$(pwd)/elasticsearch/jdk" "$ES_TARGET_DIR/jdk" || true
  echo "Linked bundled jdk into $ES_TARGET_DIR/jdk"
fi

echo "Done. To start Elasticsearch from this install run:" 
echo "  $ES_TARGET_DIR/bin/elasticsearch"
echo "If you need different version, set ES_VERSION env and re-run, e.g. ES_VERSION=8.8.2 ./install_es_in_venv.sh"

deactivate || true
