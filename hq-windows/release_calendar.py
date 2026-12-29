"""Release calendar dates, DistroKid lead times and reminder selection."""
import calendar
import datetime

DEFAULT_LEAD_DAYS = 14


def parse_iso_date(value):
    text = str(value or "").strip()
    if not text or text in ("—", "-", "None"):
        return None
    try:
        return datetime.date.fromisoformat(text[:10])
    except ValueError:
        return None


def distrokid_deadline(planned, lead_days=DEFAULT_LEAD_DAYS):
    planned = parse_iso_date(planned) if not isinstance(planned, datetime.date) else planned
    if planned is None:
        return None
    days = max(1, int(lead_days or DEFAULT_LEAD_DAYS))
    return planned - datetime.timedelta(days=days)


def month_weeks(year, month):
    """Return a 6x7 calendar of date objects, Monday-first, including padding days."""
    cal = calendar.Calendar(firstweekday=0)
    weeks = []
    for week in cal.monthdatescalendar(int(year), int(month)):
        weeks.append(list(week))
    while len(weeks) < 6:
        last = weeks[-1][-1]
        weeks.append([last + datetime.timedelta(days=i) for i in range(1, 8)])
    return weeks[:6]


def shift_month(year, month, delta):
    month = int(month) + int(delta)
    year = int(year)
    while month < 1:
        month += 12
        year -= 1
    while month > 12:
        month -= 12
        year += 1
    return year, month


def events_on_day(releases, day, lead_days=DEFAULT_LEAD_DAYS):
    day = parse_iso_date(day) if not isinstance(day, datetime.date) else day
    events = []
    if day is None:
        return events
    for release in releases or []:
        planned = parse_iso_date(release.get("planned_date"))
        if planned == day:
            events.append({"kind": "release", "date": planned, "release": release})
        deadline = distrokid_deadline(planned, lead_days) if planned else None
        if deadline == day:
            events.append({"kind": "deadline", "date": deadline, "release": release})
    return events


def month_events(releases, year, month, lead_days=DEFAULT_LEAD_DAYS):
    found = []
    for week in month_weeks(year, month):
        for day in week:
            if day.month != int(month):
                continue
            found.extend(events_on_day(releases, day, lead_days))
    return found


def upcoming_reminders(releases, today=None, lead_days=DEFAULT_LEAD_DAYS, horizon_days=10):
    """Deadlines and release dates that fall within the reminder window."""
    today = today or datetime.date.today()
    horizon = today + datetime.timedelta(days=max(1, int(horizon_days)))
    items = []
    for release in releases or []:
        planned = parse_iso_date(release.get("planned_date"))
        if planned is None:
            continue
        deadline = distrokid_deadline(planned, lead_days)
        title = release.get("title") or "Untitled release"
        if deadline and today <= deadline <= horizon:
            items.append({
                "kind": "deadline",
                "date": deadline,
                "release": release,
                "title": title,
                "message": f"DistroKid submission deadline for {title} is {deadline.isoformat()}.",
            })
        elif deadline and deadline < today <= planned:
            items.append({
                "kind": "overdue",
                "date": deadline,
                "release": release,
                "title": title,
                "message": f"{title} is past its DistroKid deadline ({deadline.isoformat()}).",
            })
        if today <= planned <= horizon:
            items.append({
                "kind": "release",
                "date": planned,
                "release": release,
                "title": title,
                "message": f"{title} is planned for {planned.isoformat()}.",
            })
    items.sort(key=lambda item: (item["date"], item["kind"], item["title"]))
    return items


def reminder_digest(items):
    if not items:
        return ""
    lines = [item["message"] for item in items[:8]]
    extra = len(items) - len(lines)
    if extra > 0:
        lines.append(f"And {extra} more date(s) on the release calendar.")
    return "\n".join(lines)
