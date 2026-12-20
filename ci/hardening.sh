#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pie Laboratories LLC
#
# What the built binaries show of their hardening, from the outside (otool, nm): a Markdown table, for the job summary.
#
#   ci/hardening.sh <binary or dylib>...
#
#   PIE              the executable loads at a random address (ASLR); dylibs always do
#   stack protector  functions check a canary before returning (they import ___stack_chk_fail)
#   fortified calls  memcpy, strcpy, snprintf... replaced by their checked versions (___*_chk), counted
#
# Not visible from the outside, so not reported: libc++'s hardening mode (bounds checks inlined in the code).
set -euo pipefail

echo "| Binary | PIE | Stack protector | Fortified calls |"
echo "|---|---|---|---|"
for f in "$@"; do
    name=$(basename "$f")
    if otool -hv "$f" | grep -q EXECUTE; then
        pie=$(otool -hv "$f" | grep -qw PIE && echo yes || echo "**no**")
    else
        pie="(dylib)"
    fi
    imports=$(nm -u "$f" 2>/dev/null || true)
    ssp=$(grep -q "___stack_chk_fail" <<<"$imports" && echo yes || echo "**no**")
    fortified=$(grep -E "^___[a-z0-9_]+_chk$" <<<"$imports" | grep -vc "___stack_chk" || true)
    echo "| $name | $pie | $ssp | $fortified |"
done
