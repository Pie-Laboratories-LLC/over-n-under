#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pie Laboratories LLC
#
# quiet.sh <label> <command...> -- runs a build step with its output kept on the runner, out of the public log: it
# prints only "<label>: ok" or "<label>: FAILED". The sources it builds are private, and compiler errors and test
# failures quote them. On a failure, reproduce it locally.
#
# SHOW, if set, is an extended regular expression: the lines of the output that match it are printed too -- a test
# run's summary line, which counts and quotes nothing.
set -u
label=$1
shift
log="${RUNNER_TEMP:-/tmp}/$(printf '%s' "$label" | tr -c 'A-Za-z0-9' '_').log"
start=$(date +%s)
"$@" > "$log" 2>&1
status=$?
elapsed=$(( $(date +%s) - start ))
if [ -n "${SHOW:-}" ]; then
    grep -E "$SHOW" "$log" | sed 's/\x1b\[[0-9;]*m//g' || true
fi
if [ "$status" -eq 0 ]; then
    echo "$label: ok (${elapsed} s)"
else
    echo "$label: FAILED (exit $status, after ${elapsed} s) -- the log stays on the runner; reproduce locally"
fi
exit "$status"
