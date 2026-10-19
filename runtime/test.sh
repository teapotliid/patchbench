#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec python -I -B "$SCRIPT_DIR/verifier_launch.py"
