"""Local HQ preferences stored in the user profile. Never holds passwords or tokens."""
import json
import pathlib

DEFAULTS = {
    "distrokid_lead_days": 14,
    "reminder_horizon_days": 10,
    "last_reminder_date": "",
    "visualiser_style": "bars",
    "hide_visualiser_chrome": False,
    "visualiser_preset": "studio",
    "visualiser_settings": {},
    "visualiser_geometry": [],
    "visualiser_opacity": 1.0,
    "visualiser_on_top": True,
    "visualiser_pip": False,
    "visualiser_dock": "window",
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
    data["visualiser_preset"] = str(data.get("visualiser_preset") or "studio")
    if not isinstance(data.get("visualiser_settings"), dict):
        data["visualiser_settings"] = {}
    if not isinstance(data.get("visualiser_geometry"), list):
        data["visualiser_geometry"] = []
    try:
        data["visualiser_opacity"] = max(0.35, min(1.0, float(data.get("visualiser_opacity", 1.0))))
    except (TypeError, ValueError):
        data["visualiser_opacity"] = 1.0
    data["visualiser_on_top"] = bool(data.get("visualiser_on_top", True))
    data["visualiser_pip"] = bool(data.get("visualiser_pip"))
    data["visualiser_dock"] = str(data.get("visualiser_dock") or "window")
    return data


def save_settings(values, path=None):
    target = pathlib.Path(path) if path else settings_path()
    current = load_settings(target)
    current.update(values or {})
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current
