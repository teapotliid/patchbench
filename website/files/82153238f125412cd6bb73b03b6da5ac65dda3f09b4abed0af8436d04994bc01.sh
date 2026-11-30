#!/bin/sh
# Deterministic harness shell; task commands and their effects remain captured.
export HISTFILE=/dev/null INPUTRC=/dev/null
exec /usr/bin/bash --noprofile --norc --noediting "$@"
