#!/usr/bin/env bash
# One-command setup for cv_acceleration (Linux, macOS, WSL).
# Usage: scripts/setup.sh           create or update the environment and run the tests
#        scripts/setup.sh --check   only report what is missing; change nothing
set -euo pipefail

cd "$(dirname "$0")/.."
ENV_NAME="cvkit"

usage() {
  cat <<USAGE
Usage: scripts/setup.sh [--check]
  (no option)  create or update the conda environment '$ENV_NAME' and run the tests
  --check      only report what is missing; change nothing
USAGE
}

CHECK_ONLY=false
case "${1:-}" in
  "") ;;
  --check) CHECK_ONLY=true ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

on_error() {
  echo >&2
  echo "Setup stopped at line $1. Fix the message above and run scripts/setup.sh again;" >&2
  echo "it is safe to repeat. See README.md, Troubleshooting." >&2
}
trap 'on_error $LINENO' ERR

missing=0
say() { printf '%s\n' "$*"; }
need() {
  if command -v "$1" >/dev/null 2>&1; then
    say "ok       $1"
  else
    say "MISSING  $1  ($2)"
    missing=1
  fi
}

if ! command -v conda >/dev/null 2>&1; then
  say "MISSING  conda  (install Miniforge: https://github.com/conda-forge/miniforge)"
  exit 1
fi
say "ok       conda"
if command -v claude >/dev/null 2>&1; then
  say "ok       claude"
else
  say "TODO     claude  (install Claude Code: https://claude.com/claude-code)"
fi

env_exists() { conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; }

if $CHECK_ONLY; then
  if env_exists; then
    say "ok       conda environment '$ENV_NAME'"
    for tool in tectonic pdfinfo gh; do
      if conda run -n "$ENV_NAME" which "$tool" >/dev/null 2>&1; then
        say "ok       $tool"
      else
        say "MISSING  $tool in '$ENV_NAME'"
        missing=1
      fi
    done
  else
    say "MISSING  conda environment '$ENV_NAME'  (run scripts/setup.sh)"
    missing=1
  fi
  exit "$missing"
fi

if env_exists; then
  say "Updating environment '$ENV_NAME'..."
  conda env update -n "$ENV_NAME" -f environment.yml --prune
else
  say "Creating environment '$ENV_NAME'..."
  conda env create -n "$ENV_NAME" -f environment.yml
fi

say "Installing cvkit..."
conda run --no-capture-output -n "$ENV_NAME" pip install -c constraints.txt -e ".[dev]"

say "Running the tests (the first PDF build downloads LaTeX files; this needs a network)..."
conda run --no-capture-output -n "$ENV_NAME" pytest -q

if conda run -n "$ENV_NAME" gh auth status >/dev/null 2>&1; then
  say "ok       gh is signed in"
else
  say "TODO     run: conda activate $ENV_NAME && gh auth login"
fi

cat <<NEXT

Setup finished. Next:
  conda activate $ENV_NAME
  claude
Then type /cv-interview. See README.md, step 3.
NEXT
