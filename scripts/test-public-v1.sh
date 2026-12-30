#!/usr/bin/env bash
# Offline release pointer tests. Use disposable repositories only.
set -euo pipefail
resolver="$(cd "$(dirname "$0")" && pwd)/resolve-public-v1.sh"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
git init -q "$work/remote"
git init -q "$work/client"
git -C "$work/client" remote add origin "$work/remote"
cd "$work/remote"
git config user.name 'Test fixture'
git config user.email 'fixture@example.invalid'
mkdir action
publish_fixture() {
  printf '%s\n' "$1" > action/release-tag.txt
  git add action/release-tag.txt
  git commit -qm "fixture $1"
  git tag -f v1 >/dev/null
}
expect_rejection() {
  if git -C "$work/client" rev-parse --git-dir >/dev/null && (cd "$work/client" && bash "$resolver") >"$work/out" 2>"$work/err"; then
    echo "Unexpected acceptance of $1" >&2
    exit 1
  fi
  test ! -s "$work/out"
  echo "PASS rejected $1"
}
publish_fixture v0.1.0-alpha.6
git tag v0.1.0-alpha.6
expect_rejection alpha
publish_fixture v1.0.0
git branch v1.0.0
expect_rejection branch-only
git tag -a v1.0.0 -m release
test "$(cd "$work/client" && bash "$resolver")" = v1.0.0
echo "PASS matching annotated release"
publish_fixture v1.0.1
git tag v1.0.1 'HEAD~1'
expect_rejection mismatched-commit
git tag -f v1.0.1 >/dev/null
test "$(cd "$work/client" && bash "$resolver")" = v1.0.1
echo "PASS matching lightweight release"
git tag -d v1 >/dev/null
expect_rejection missing-channel
