# Calendar integration

Use EventKit for local metadata and Reminders. A local read-back proves only the local state. For a secondary check use `icalBuddy -ic '<Cal1,Cal2>' eventsToday`, replacing the placeholder with exact configured names. Unfiltered subscription calendars can hang. A missing result cannot establish that a write failed.

## Private iCloud access

Provide `ICLOUD_CALDAV_USERNAME` and `ICLOUD_CALDAV_APP_PASSWORD` through a secure process environment, or supply `--credentials-stdin` with a JSON object containing `username` and `app_password` from a trusted secret provider. Do not put secrets in arguments, history or reports. With `--from-sops`, SOPS must decrypt JSON containing the two uppercase keys. The path comes from `--sops-file`, then `CALENDAR_MANAGER_SOPS_FILE`, then private `sops_file`. Use an absolute path or `~/` path. An unset path returns `sops_file_not_configured`. Never use the insecure loopback test option with real credentials.

Run `python3 -B scripts/cal_caldav.py COMMAND --help` for options. Add the selected credential flags after the command. Discover checks capabilities on the calendar home. With an allowlist, discovery filters to matching calendars. Resolve the exact collection and resource through `list` and `event-get`. Match the UID, time and title against the intended event. An EventKit event ID is not a DAV resource filename.

```sh
python3 -B scripts/cal_caldav.py list --calendar Work --start 2027-06-15 --end 2027-06-16
python3 -B scripts/cal_caldav.py event-get --calendar Work --resource "$resource"
python3 -B scripts/cal_caldav.py attach-add --calendar Work --resource "$resource" --file "$original"
python3 -B scripts/cal_caldav.py attach-verify --calendar Work --resource "$resource" --managed-id "$managed_id" --file "$original"
```

`event-create` needs a title and interval. Use `event-update` for selected fields. Creates use `If-None-Match` and changes use a strong ETag with `If-Match`. Preserve untouched ICS properties, exceptions and attachments. Stop for unknown time zones, recurring series scope or ETag conflicts. `event-delete --dry-run` previews the full resource, which can contain a series. After timeout or 5xx inspect the independent GET before considering another operation. An `unknown` outcome requires reconciliation. Never repeat an attachment POST blindly.

## RFC 8607 evidence

Keep originals at or below 20 MiB. An ASCII upload name may replace the local filename without changing bytes. A 200 response, Location header or local link alone cannot prove native linkage. Require the same UID and one new MANAGED-ID in a fresh GET, then download and compare SHA-256. Report `event_metadata_saved`, `attachment_uploaded`, `native_attachment_linked` and `phone_access_verified` separately. A failed download leaves byte verification unresolved. Keep `phone_access_verified=unverified_requires_device_check` until a person opens the file on that device. To undo an authorized upload use `attach-remove --calendar Work --resource "$resource" --managed-id "$managed_id"` and verify only that ID disappeared. Never delete the event as attachment cleanup.
