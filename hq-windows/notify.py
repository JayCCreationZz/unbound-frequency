"""In-app and optional Windows toast reminders. No extra packages required."""
import subprocess
import sys


def windows_toast(title, body):
    """Show a Windows toast when WinRT is available. Returns True on success."""
    if sys.platform != "win32":
        return False
    title = str(title or "Unbound Frequency HQ").replace("'", "''")[:80]
    body = str(body or "").replace("'", "''")[:240]
    script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text>{title}</text><text>{body}</text></binding></visual></toast>')
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Unbound Frequency HQ').Show($toast)
"""
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=8, check=False)
        return completed.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
