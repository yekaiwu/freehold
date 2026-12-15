#!/bin/sh
# Freehold installer — macOS / Linux.
# Installs Ollama if missing (with your confirmation), then runs Freehold
# via uvx/pipx so nothing pollutes your system Python.
set -eu

if ! command -v ollama >/dev/null 2>&1; then
  echo "Freehold uses Ollama as its local inference engine (free, open source)."
  printf "Install Ollama now? [Y/n] "
  read -r answer
  case "$answer" in
    n|N|no) echo "Skipping. Install it later from https://ollama.com/download";;
    *)
      if [ "$(uname)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
        brew install ollama
      else
        curl -fsSL https://ollama.com/install.sh | sh
      fi
      ;;
  esac
fi

if command -v uvx >/dev/null 2>&1; then
  exec uvx freehold "$@"
elif command -v pipx >/dev/null 2>&1; then
  exec pipx run freehold "$@"
elif command -v python3 >/dev/null 2>&1; then
  echo "Tip: install uv (https://docs.astral.sh/uv/) for one-command runs."
  exec python3 -m pip install --user --quiet freehold && exec freehold "$@"
else
  echo "Python 3.9+ is required: https://www.python.org/downloads/"
  exit 1
fi
