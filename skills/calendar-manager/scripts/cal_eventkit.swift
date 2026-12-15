import Foundation
import EventKit

typealias JSON = [String: Any]
struct Policy: Decodable {
    let calendars: [String], reminders: [String], zone: String

    static func load() -> Policy {
        let process = Process(), pipe = Pipe()
        let script = URL(fileURLWithPath: #filePath).deletingLastPathComponent().appendingPathComponent("calendar_config.py")
        process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        process.arguments = ["python3", "-B", script.path]
        process.standardOutput = pipe
        do { try process.run() } catch { fail("config_unavailable") }
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()
        if process.terminationStatus == 2, let error = try? JSONSerialization.jsonObject(with: data) as? JSON {
            finish(error, 2)
        }
        guard process.terminationStatus == 0, let policy = try? JSONDecoder().decode(Policy.self, from: data) else {
            fail("config_unavailable")
        }
        return policy
    }

    func check(_ name: String, reminder: Bool) {
        if reminder && reminders.isEmpty { return }
        if !reminder && calendars.isEmpty {
            finish(["error": "allowed_calendars_not_configured",
                    "hint": "Set allowed_calendars in ~/.agents/private/calendar-manager/config.json"], 2)
        }
        guard (reminder ? reminders : calendars).contains(where: { $0.utf8.elementsEqual(name.utf8) }) else {
            fail(reminder ? "reminder_list_forbidden" : "calendar_forbidden")
        }
    }
}
let policy = Policy.load()
guard let zone = TimeZone(identifier: policy.zone) else { fail("invalid_timezone") }
let iso: ISO8601DateFormatter = {
    let f = ISO8601DateFormatter()
    f.timeZone = zone
    return f
}()

func sourceTitle(_ title: String) -> String {
    title.contains("@") || title.contains("://") ? "[redacted]" : title
}
func finish(_ value: JSON, _ code: Int32 = 0) -> Never {
    guard let data = try? JSONSerialization.data(withJSONObject: value, options: [.sortedKeys]) else {
        print("{\"error\":\"serialization_failed\"}")
        exit(2)
    }
    print(String(decoding: data, as: UTF8.self))
    exit(code)
}
func fail(_ reason: String) -> Never { finish(["error": reason], 2) }
func date(_ input: String) -> Date {
    if let d = iso.date(from: input) { return d }
    let f = DateFormatter()
    f.locale = Locale(identifier: "en_US_POSIX")
    f.timeZone = zone
    let s = input.replacingOccurrences(of: "T", with: " ")
    f.dateFormat = s.count == 10 ? "yyyy-MM-dd" : (s.count == 16 ? "yyyy-MM-dd HH:mm" : "yyyy-MM-dd HH:mm:ss")
    guard let d = f.date(from: s), f.string(from: d) == s else { fail("invalid_date") }
    return d
}
func checkRange(_ start: Date, _ end: Date) {
    guard start < end else { fail("end_must_follow_start") }
    guard end.timeIntervalSince(start) <= 365 * 86400 else { fail("split_long_range") }
}
struct Options {
    var values = [String: String]()
    var minutes = [Int]()
    init(_ args: [String], _ keys: String) {
        let accepted = Set(keys.split(separator: " ").map { "--" + $0 })
        var it = args.makeIterator()
        while let key = it.next() {
            guard accepted.contains(key), values[key] == nil else { fail("invalid_or_duplicate_option") }
            if key == "--allow-conflict" || key == "--all-day" || key == "--dry-run" { values[key] = "yes"; continue }
            guard let v = it.next(), !v.hasPrefix("--") else { fail("missing_value") }
            if key == "--alarm-min" {
                guard let n = Int(v), n >= 0, n <= Int.max / 60 else { fail("alarm_min_requires_nonnegative_minutes") }
                if !minutes.contains(n) { minutes.append(n) }
            } else { values[key] = v }
        }
    }
    subscript(_ key: String) -> String? { values["--" + key] }
    func required(_ key: String) -> String {
        guard let s = self[key], !s.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { fail("missing_" + key) }
        return s
    }
}
struct Scope {
    let title: String, id: String, writable: Bool, source: EKSourceType
    var eligible: Bool { writable && source == .calDAV }
}
func select(_ name: String, _ choices: [Scope], reminder: Bool = false) -> String {
    policy.check(name, reminder: reminder)
    let matches = choices.filter { $0.title.utf8.elementsEqual(name.utf8) && (reminder ? $0.writable : $0.eligible) }
    guard matches.count == 1 else { fail("calendar_missing_or_ambiguous") }
    return matches[0].id
}
func authorize(_ auth: EKAuthorizationStatus, reminder: Bool) {
    guard auth == .fullAccess else { fail(reminder ? "reminder_full_access_required" : "event_full_access_required") }
}
func scope(_ c: EKCalendar) -> Scope {
    Scope(title: c.title, id: c.calendarIdentifier, writable: c.allowsContentModifications, source: c.source.sourceType)
}
struct Slot: Equatable {
    let title: String, start: Date, end: Date, location: String
    func overlaps(_ other: Slot) -> Bool { start < other.end && end > other.start }
}
func slot(_ event: EKEvent) -> Slot {
    Slot(title: event.title ?? "", start: event.startDate, end: event.endDate, location: event.location ?? "")
}
func checkAdd(_ candidate: Slot, _ existing: [Slot], allow: Bool) -> Int? {
    if let i = existing.firstIndex(of: candidate) { return i }
    if !allow && existing.contains(where: candidate.overlaps) { finish(["status": "conflict_detected"], 3) }
    return nil
}
func replaceAlarms(_ item: EKCalendarItem, _ o: Options) {
    if !o.minutes.isEmpty { item.alarms = o.minutes.map { EKAlarm(relativeOffset: -Double($0) * 60.0) } }
}
func eventJSON(_ e: EKEvent) -> JSON {
    let alarms = (e.alarms ?? []).map { a -> JSON in
        if let d = a.absoluteDate { return ["absolute_date": iso.string(from: d)] }
        return ["relative_offset_seconds": a.relativeOffset, "minutes_before": -a.relativeOffset / 60.0]
    }
    return ["event_id": e.eventIdentifier ?? "", "external_id": e.calendarItemExternalIdentifier ?? "",
            "calendar": e.calendar.title, "title": e.title ?? "", "location": e.location ?? "", "notes": e.notes ?? "",
            "start": iso.string(from: e.startDate), "end": iso.string(from: e.endDate), "all_day": e.isAllDay, "alarms": alarms]
}
func reminderJSON(_ r: EKReminder) -> JSON {
    ["reminder_id": r.calendarItemIdentifier, "title": r.title ?? "", "list": r.calendar.title,
     "completed": r.isCompleted, "notes": r.notes ?? "", "due": r.dueDateComponents?.date.map(iso.string) ?? ""]
}
func deleteItem(_ o: Options, kind: String, id: String, item: @autoclosure () -> JSON,
                remove: () throws -> Void) throws -> Never {
    if o["dry-run"] != nil { finish(["status": "dry_run", kind: item()]) }
    try remove()
    finish(["status": "deleted", kind + "_id": id])
}
func reminders(_ cmd: String, _ store: EKEventStore, _ c: EKCalendar, _ o: Options) throws -> Never {
    if cmd == "reminders-list" {
        let p = store.predicateForReminders(in: [c])
        store.fetchReminders(matching: p) { items in
            guard let items = items else { fail("reminder_fetch_failed") }
            finish(["reminders": items.filter { o["title"] == nil || $0.title == o["title"] }.map(reminderJSON)])
        }
        DispatchQueue.global().asyncAfter(deadline: .now() + 20) { fail("reminder_fetch_timeout") }
        dispatchMain()
    }
    let r: EKReminder
    if cmd == "reminders-add" {
        r = EKReminder(eventStore: store)
        r.calendar = c
        r.title = o.required("title")
        r.notes = o["notes"]
        if let due = o["due"] {
            var cal = Calendar(identifier: .gregorian)
            cal.timeZone = zone
            r.dueDateComponents = cal.dateComponents([.year,.month,.day,.hour,.minute,.timeZone], from: date(due))
        }
    } else {
        let id = o.required("reminder-id")
        guard let found = store.calendarItem(withIdentifier: id) as? EKReminder, found.calendarItemIdentifier == id,
              found.calendar.calendarIdentifier == c.calendarIdentifier else { fail("reminder_not_found_in_list") }
        r = found
        if cmd == "reminders-delete" {
            try deleteItem(o, kind: "reminder", id: id, item: reminderJSON(r)) {
                try store.remove(r, commit: true)
            }
        }
        r.isCompleted = true
    }
    try store.save(r, commit: true)
    finish(["status": cmd == "reminders-add" ? "created" : "completed", "reminder": reminderJSON(r)])
}
func run(_ args: [String]) throws -> Never {
    let fields = " title start end location notes alarm-min"
    let commands = ["status":"", "calendars":"", "list":"calendar start end", "add":"calendar allow-conflict all-day" + fields,
                    "update":"calendar event-id" + fields, "verify":"calendar event-id", "delete":"calendar event-id dry-run",
                    "reminders-lists":"", "reminders-list":"list title", "reminders-add":"list title notes due",
                    "reminders-complete":"list reminder-id", "reminders-delete":"list reminder-id dry-run"]
    guard let cmd = args.first, let keys = commands[cmd] else { fail("unknown_command") }
    if cmd == "status" {
        finish(["event_auth": EKEventStore.authorizationStatus(for: .event).rawValue,
                "reminder_auth": EKEventStore.authorizationStatus(for: .reminder).rawValue])
    }
    let reminder = cmd.hasPrefix("reminders-")
    let discovery = cmd == "calendars" || cmd == "reminders-lists"
    if !discovery && !reminder && policy.calendars.isEmpty { policy.check("", reminder: false) }
    let o = Options(Array(args.dropFirst()), keys)
    let target = discovery ? "" : o.required(reminder ? "list" : "calendar")
    if !discovery { policy.check(target, reminder: reminder) }
    let type: EKEntityType = reminder ? .reminder : .event
    authorize(EKEventStore.authorizationStatus(for: type), reminder: reminder)
    let store = EKEventStore()
    let calendars = store.calendars(for: type)
    if discovery {
        let rows = calendars.map { c -> JSON in
            ["title": c.title, "source": sourceTitle(c.source.title),
             "source_type": c.source.sourceType.rawValue, "writable": c.allowsContentModifications]
        }
        finish([reminder ? "lists" : "calendars": rows])
    }
    let id = select(target, calendars.map(scope), reminder: reminder)
    guard let c = calendars.first(where: { $0.calendarIdentifier == id }) else { fail("calendar_missing") }
    if reminder { try reminders(cmd, store, c, o) }
    func query(_ s: Date, _ e: Date) -> [EKEvent] {
        checkRange(s, e)
        return store.events(matching: store.predicateForEvents(withStart: s, end: e, calendars: [c]))
    }
    let event: EKEvent
    if cmd == "list" || cmd == "add" {
        let s = date(o.required("start")), e = date(o.required("end"))
        let existing = query(s, e)
        if cmd == "list" { finish(["events": existing.map(eventJSON)]) }
        let candidate = Slot(title: o.required("title"), start: s, end: e, location: o["location"] ?? "")
        if let i = checkAdd(candidate, existing.map(slot), allow: o["allow-conflict"] != nil) {
            finish(["status": "duplicate_skipped", "event": eventJSON(existing[i])])
        }
        event = EKEvent(eventStore: store)
        event.calendar = c
        event.timeZone = zone
        event.isAllDay = o["all-day"] != nil
        event.startDate = s
        event.endDate = e
    } else {
        let key = o.required("event-id")
        guard let found = store.event(withIdentifier: key), found.eventIdentifier == key,
              found.calendar.calendarIdentifier == id else { fail("event_not_found_in_calendar") }
        event = found
        if cmd == "verify" { finish(["event": eventJSON(event)]) }
        guard !event.hasRecurrenceRules && !event.isDetached else { fail("recurrence_scope_required") }
        if cmd == "delete" {
            try deleteItem(o, kind: "event", id: key, item: eventJSON(event)) {
                try store.remove(event, span: .thisEvent, commit: true)
            }
        }
        let s = o["start"].map(date) ?? event.startDate!, e = o["end"].map(date) ?? event.endDate!
        checkRange(s, e)
        if o["start"] != nil || o["end"] != nil { event.startDate = s; event.endDate = e }
    }
    if event.isAllDay {
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = zone
        guard cal.startOfDay(for: event.startDate) == event.startDate, cal.startOfDay(for: event.endDate) == event.endDate else { fail("all_day_requires_midnight") }
    }
    if o["title"] != nil { event.title = o.required("title") }
    if let location = o["location"] { event.location = location }
    if let notes = o["notes"] { event.notes = notes }
    replaceAlarms(event, o)
    try store.save(event, span: .thisEvent, commit: true)
    finish(["status": cmd == "add" ? "created" : "updated", "event": eventJSON(event)])
}
#if !POLICY_TEST
do { try run(Array(CommandLine.arguments.dropFirst())) } catch { fail("eventkit_write_unknown_verify_before_retry") }
#endif
