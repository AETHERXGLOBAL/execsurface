#!/usr/bin/env bash
# Resolve only fetched tag objects. A branch or a stale local tag cannot stand in
# for either the stable channel or the immutable release it advertises.
set -euo pipefail

fetch_commit() {
  git fetch --quiet --no-tags origin "refs/tags/$1" || return 1
  git rev-parse --verify 'FETCH_HEAD^{commit}'
}

stable="$(fetch_commit v1)"
version="$(git show "$stable:action/release-tag.txt")"
if [[ ! "$version" =~ ^v1\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]; then
  echo "Expected a stable v1 release in the public Action" >&2
  exit 1
fi
immutable="$(fetch_commit "$version")"
if [[ "$stable" != "$immutable" ]]; then
  echo "The public v1 channel and its immutable release disagree" >&2
  exit 1
fi
printf '%s\n' "$version"
