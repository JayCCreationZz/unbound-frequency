"""Read-only updater for the official GitHub Actions Windows artifact.

Updates are opt-in; never install unverified binaries or execute downloaded code.
GitHub's Actions artifacts usually require a signed-in browser to download.
"""
import re
import requests

OWNER = "JayCCreationZz"
REPOSITORY = "unbound-frequency"
WORKFLOW = "build-windows-hq.yml"
ARTIFACT_NAME = "Unbound-Frequency-HQ-Windows"
API = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "Unbound-Frequency-HQ-Updater"}

try:
    from build_meta import BUILD_SHA, VERSION
except ImportError:
    BUILD_SHA, VERSION = "", "2.4-dev"


def validate_sha(value):
    return bool(re.fullmatch(r"[a-fA-F0-9]{40}", str(value)))


def latest_available_build(session=None):
    """Return the newest completed successful build that has an unexpired artifact."""
    requester = session or requests
    runs_url = API + f"/actions/workflows/{WORKFLOW}/runs"
    response = requester.get(
        runs_url,
        params={"branch": "main", "status": "success", "per_page": 15},
        headers=HEADERS, timeout=15)
    response.raise_for_status()
    runs = response.json().get("workflow_runs", [])
    for run in runs:
        run_id = run.get("id")
        sha = run.get("head_sha", "")
        if not isinstance(run_id, int) or not validate_sha(sha):
            continue
        if run.get("conclusion") != "success" or run.get("status") != "completed":
            continue
        artifacts = requester.get(
            API + f"/actions/runs/{run_id}/artifacts",
            headers=HEADERS, timeout=15)
        artifacts.raise_for_status()
        files = artifacts.json().get("artifacts", [])
        match = next((a for a in files if a.get("name") == ARTIFACT_NAME
                      and not a.get("expired", True)), None)
        if match:
            return {
                "sha": sha.lower(),
                "run_id": run_id,
                "url": f"https://github.com/{OWNER}/{REPOSITORY}/actions/runs/{run_id}",
                "artifact_name": ARTIFACT_NAME,
                "digest": match.get("digest") or "",
                "date": run.get("created_at") or "",
            }
    return None


def compare_builds(current_sha, latest):
    """Avoid claiming an update is needed for unstamped local development builds."""
    if not latest:
        return "unavailable"
    if not validate_sha(current_sha):
        return "unknown"
    if current_sha.lower() == latest["sha"]:
        return "current"
    return "update_available"

def latest_available_installer(session=None):
    """Prefer permanent GitHub Releases to temporary GitHub Actions artifacts."""
    requester = session or requests
    response = requester.get(
        API + "/releases/latest", headers=HEADERS, timeout=15)
    if response.status_code == 404:
        return latest_available_build(requester)
    response.raise_for_status()
    release = response.json()
    exe = next((
        file for file in release.get("assets", [])
        if file.get("name") == "Unbound-Frequency-HQ.exe"
        and file.get("state") == "uploaded"
    ), None)
    if exe is None:
        return latest_available_build(requester)
    return {
        "sha": release.get("target_commitish") or "",
        "version": (release.get("tag_name") or "").lstrip("v"),
        "url": release.get("html_url")
               or f"https://github.com/{OWNER}/{REPOSITORY}/releases",
        "artifact_name": "Unbound-Frequency-HQ.exe",
        "digest": exe.get("digest") or "",
        "date": release.get("published_at") or "",
        "is_release": True,
    }


def compare_installers(current_sha, current_version, available):
    """Semantic releases outrank action run commits from a different workflow."""
    if available and available.get("is_release"):
        def digits(value):
            values = str(value).split(".")
            if not values or not all(item.isdigit() for item in values):
                return None
            return tuple(int(item) for item in (values + ["0", "0"])[:3])
        installed = digits(current_version)
        remote = digits(available.get("version"))
        if installed is not None and remote is not None:
            if installed >= remote:
                return "current"
            return "update_available"
    return compare_builds(current_sha, available)
