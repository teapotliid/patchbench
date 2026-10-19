#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -r /root/workspace/task_input.json
exec python -B "$SCRIPT_DIR/produce.py"
