#!/usr/bin/env bash
# User-local runtime; no sudo, no global package changes.
set -euo pipefail
cd "$(dirname "$0")"
case "$(uname -s)" in
 Darwin) root="$HOME/Library/Application Support/AutoResearch";;
 Linux) root="${XDG_DATA_HOME:-$HOME/.local/share}/AutoResearch";;
 *) echo "Use the Windows installer on Windows"; exit 1;;
esac
runtime="$root/runtime"
if [ -e "$runtime" ]; then echo "Runtime already exists; preserve it or choose AUTORESEARCH_PYTHON explicitly."; exit 1; fi
python="${PYTHON3:-python3}"
"$python" -c 'import sys; assert sys.version_info[:2]==(3,12), "Python 3.12 required"'
mkdir -p "$root"
"$python" -m venv "$runtime"
"$runtime/bin/python" -m pip install --only-binary=:all: -r runtime-requirements.txt
"$runtime/bin/python" -I -c 'import sqlite3,ssl,matplotlib,PIL,psutil,numpy,pypdf; print("Runtime ready")'
