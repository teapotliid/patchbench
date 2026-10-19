#!/bin/sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
test -r /root/workspace/task_input.json
cp "$SCRIPT_DIR/solution.py" /root/workspace/solution.py
