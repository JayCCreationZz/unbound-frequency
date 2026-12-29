"""Local HQ preferences stored in the user profile. Never holds passwords or tokens."""
import json
import pathlib

DEFAULTS = {
    "distrokid_lead_days": 14,
    "reminder_horizon_days": 10,
    "last_reminder_date": "",
    "visualiser_style": "bars",
    "hide_visualiser_chrome": False,
}


def settings_path():
    folder = pathlib.Path.home() / ".unbound-frequency-hq"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


def load_settings(path=None):
    target = pathlib.Path(path) if path else settings_path()
    data = dict(DEFAULTS)
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return data
    if not isinstance(raw, dict):
        return data
    data.update({k: raw[k] for k in DEFAULTS if k in raw})
    try:
        data["distrokid_lead_days"] = max(1, min(90, int(data["distrokid_lead_days"])))
    except (TypeError, ValueError):
        data["distrokid_lead_days"] = DEFAULTS["distrokid_lead_days"]
    try:
        data["reminder_horizon_days"] = max(1, min(60, int(data["reminder_horizon_days"])))
    except (TypeError, ValueError):
        data["reminder_horizon_days"] = DEFAULTS["reminder_horizon_days"]
    data["visualiser_style"] = str(data.get("visualiser_style") or "bars")
    data["hide_visualiser_chrome"] = bool(data.get("hide_visualiser_chrome"))
    data["last_reminder_date"] = str(data.get("last_reminder_date") or "")
    return data


def save_settings(values, path=None):
    target = pathlib.Path(path) if path else settings_path()
    current = load_settings(target)
    current.update(values or {})
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current
