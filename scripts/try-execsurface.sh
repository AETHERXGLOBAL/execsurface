#!/usr/bin/env bash
# Run a controlled change in a fresh directory using an installed CLI.
set -euo pipefail
bin="$(command -v "${1:-execsurface}")" || { echo "Install ExecSurface first." >&2; exit 2; }
bin="$(realpath "$bin")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cd "$work"
"$bin" --version
"$bin" doctor
# Also check the native commands. Drift and target success are separate.
baseline=(/bin/bash --noprofile --norc -c 'true')
changed=(/bin/bash --noprofile --norc -c 'true; /bin/echo changed >/dev/null')
"${baseline[@]}"
"${changed[@]}"
"$bin" learn --output accepted.json -- "${baseline[@]}"
before="$(sha256sum accepted.json)"
check() {
  local expected="$1" code="$2" status=0 message
  shift 2
  message="$("$bin" check --baseline accepted.json -- "$@" 2>&1)" || status=$?
  if [[ "$status" -ne "$code" ]] || ! grep -Fxq "ExecSurface: $expected" <<<"$message"; then
    printf '%s\n' "$message" >&2
    exit 1
  fi
  test "$(sha256sum accepted.json)" = "$before"
  printf '%-7s exit=%s  %s\n' "$expected" "$status" "${!#}"
}
check PASS 0 "${baseline[@]}"
check REVIEW 10 "${changed[@]}"
check PASS 0 "${baseline[@]}"
echo "Verified the extra process was detected and the baseline stayed unchanged."
