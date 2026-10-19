#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python -B "$SCRIPT_DIR/main.py" "$1" "$2"
