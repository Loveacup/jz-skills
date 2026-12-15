#!/bin/sh
# Legacy desktop only. Requires Calendar Automation and EventKit full access.
set -eu
[ "$#" -le 3 ] || exit 2
case "${3---dry-run}" in --dry-run|--apply) ;; *) exit 2;; esac
exec python3 -B "$(dirname "$0")/archive_old_events.py" "${3---dry-run}" -- "${2-90}" "${1-}"
