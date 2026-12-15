# EventKit command examples

Replace all names and dates. Run each write only for an authorized request. Use the returned ID for the next step.

```sh
cal=scripts/cal_eventkit.sh
"$cal" list --calendar Work --start 2027-06-15 --end 2027-06-16
"$cal" add --calendar Work --title Review --start 2027-06-15T10:00 --end 2027-06-15T11:00 --location Studio --alarm-min 30 --alarm-min 0
"$cal" verify --calendar Work --event-id "$event_id"
"$cal" update --calendar Work --event-id "$event_id" --location Annex --alarm-min 15
"$cal" delete --calendar Work --event-id "$event_id" --dry-run
"$cal" reminders-list --list Tasks --title 'Submit receipt'
"$cal" reminders-add --list Tasks --title 'Submit receipt' --due 2027-06-16T09:00
"$cal" reminders-complete --list Tasks --reminder-id "$reminder_id"
"$cal" reminders-delete --list Tasks --reminder-id "$reminder_id" --dry-run
```

Use `--all-day` on add with midnight boundaries and an exclusive end. Split queries into intervals of at most 365 days. Use `--notes` only for necessary details. Review a deletion preview with the user before removing `--dry-run`.
