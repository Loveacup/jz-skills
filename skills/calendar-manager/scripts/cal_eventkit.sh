#!/bin/sh
set -eu
umask 077
dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
src=$dir/cal_eventkit.swift
cache=${CALENDAR_MANAGER_CACHE_DIR:-$HOME/Library/Caches/calendar-manager}
root=$(dirname "$dir")
case "$cache/" in "$root/"*) echo '{"error":"unsafe_cache_path"}'; exit 2;; esac
fallback() { exec swift "$src" "$@"; }
mkdir -p "$cache" || fallback "$@"
cache=$(CDPATH= cd -P "$cache" && pwd) || fallback "$@"
case "$cache/" in "$root/"*) echo '{"error":"unsafe_cache_path"}'; exit 2;; esac
source_hash=$(shasum -a 256 "$src") || fallback "$@"
hash=$(printf '%s' "$source_hash" | shasum -a 256) || fallback "$@"
bin=$cache/cal_eventkit-${hash%% *}
if [ ! -x "$bin" ]; then
    tmp=$(mktemp -d "$cache/build.XXXXXXXX") || fallback "$@"
    trap 'rm -rf "$tmp"' EXIT
    trap 'exit 1' HUP INT TERM
    if ! swiftc -O "$src" -o "$tmp/bin" || ! mv -f "$tmp/bin" "$bin"; then
        rm -rf "$tmp"
        fallback "$@"
    fi
    rmdir "$tmp"
    trap - EXIT HUP INT TERM
fi
exec "$bin" "$@"
