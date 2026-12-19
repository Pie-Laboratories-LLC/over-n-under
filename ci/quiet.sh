#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pie Laboratories LLC
#
# quiet.sh <label> <command...> -- runs a build step with its output kept off the public log: it prints only
# "<label>: ok" or "<label>: FAILED". The sources it builds are private, and compiler errors and test failures quote
# them.
#
# On a failure the log is encrypted to the maintainer's public key (ci/logs.age.pub, an age recipient) into
# $RUNNER_TEMP/logs/, which the workflow attaches to the run: anyone can download it, only the maintainer can read it
# (age -d -i <key> <file>). Without that key file, the log stays on the runner.
#
# SHOW, if set, is an extended regular expression: the lines of the output that match it are printed too -- a test
# run's summary line, which counts and quotes nothing.
set -u
label=$1
shift
name=$(printf '%s' "$label" | tr -c 'A-Za-z0-9' '_')
log="${RUNNER_TEMP:-/tmp}/$name.log"
start=$(date +%s)
"$@" > "$log" 2>&1
status=$?
elapsed=$(( $(date +%s) - start ))
if [ -n "${SHOW:-}" ]; then
    grep -E "$SHOW" "$log" | sed 's/\x1b\[[0-9;]*m//g' || true
fi
if [ "$status" -eq 0 ]; then
    echo "$label: ok (${elapsed} s)"
    exit 0
fi
here=$(cd "$(dirname "$0")" && pwd)
if [ -s "$here/logs.age.pub" ] && command -v age > /dev/null 2>&1; then
    mkdir -p "${RUNNER_TEMP:-/tmp}/logs"
    age -R "$here/logs.age.pub" -o "${RUNNER_TEMP:-/tmp}/logs/$name.log.age" "$log"
    echo "$label: FAILED (exit $status, after ${elapsed} s) -- its log, encrypted, is attached to the run (logs-encrypted)"
else
    echo "$label: FAILED (exit $status, after ${elapsed} s) -- its log stays on the runner; reproduce locally"
fi
exit "$status"
