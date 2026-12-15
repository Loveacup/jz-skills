#!/usr/bin/osascript
use framework "Foundation"
use framework "OSAKit"
use scripting additions

-- Preview only. Validate the same private policy even when invoked directly.
on run argv
    set sourceName to ""
    if (count argv) > 1 then set sourceName to item 2 of argv
    set here to POSIX path of (path to me)
    set helper to (do shell script "/usr/bin/dirname " & quoted form of here) & "/calendar_config.py"
    try
        do shell script "/usr/bin/env python3 -B " & quoted form of helper & " " & quoted form of sourceName
    on error msg number rc
        set output to current application's NSString's stringWithString:(msg & linefeed)
        (current application's NSFileHandle's fileHandleWithStandardOutput())'s writeData:(output's dataUsingEncoding:4)
        -- osascript maps AppleScript errors to 1. Only exit our CLI host, never a script editor.
        if (current application's NSProcessInfo's processInfo()'s processName() as text) is "osascript" then
            set js to current application's OSALanguage's languageForName:"JavaScript"
            set stopCLI to current application's OSAScript's alloc()'s initWithSource:"ObjC.import('stdlib'); $.exit(2)" language:js
            stopCLI's executeAndReturnError:(missing value)
        end if
        error "calendar forbidden"
    end try
    set daysBack to 90
    if (count argv) > 2 then error "unexpected archive destination"
    if (count argv) > 0 then set daysBack to item 1 of argv as integer
    if daysBack < 1 or daysBack > 36500 then error "invalid cutoff"
    set cutoffDate to (current date) - (daysBack * days)
    tell application "Calendar"
        set candidates to every calendar whose name is sourceName
        if (count candidates) is not 1 then error "missing or ambiguous calendar"
        set sourceCal to item 1 of candidates
        if (id of (name of sourceCal as text)) is not (id of sourceName) then error "calendar forbidden"
        if not (writable of sourceCal) then error "read only"
        set oldItems to every event of sourceCal whose end date < cutoffDate
        set archiveIDs to {}
        repeat with ev in oldItems
            if (count archiveIDs) ≥ 300 then exit repeat
            if (recurrence of ev) is missing value and (summary of ev) does not start with "[Archived] " then
                set end of archiveIDs to (uid of ev as text)
            end if
        end repeat
    end tell
    set AppleScript's text item delimiters to linefeed
    return archiveIDs as text
end run
