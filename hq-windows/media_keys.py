"""Global Windows media keys and in-app playback shortcuts.

RegisterHotKey is used on Windows via ctypes. Other platforms keep the in-app
shortcuts only. Failures never crash HQ.
"""
import sys
import threading

VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

MEDIA_KEYS = (
    (1, VK_MEDIA_PLAY_PAUSE, "play_pause"),
    (2, VK_MEDIA_NEXT_TRACK, "next"),
    (3, VK_MEDIA_PREV_TRACK, "previous"),
    (4, VK_MEDIA_STOP, "stop"),
)

IN_APP_SHORTCUTS = {
    "space": "play_pause",
    "Left": "previous",
    "Right": "next",
    "Up": "volume_up",
    "Down": "volume_down",
}


def shortcut_action(keysym):
    return IN_APP_SHORTCUTS.get(str(keysym or ""))


def typing_widget(widget):
    if widget is None:
        return False
    name = widget.winfo_class() if hasattr(widget, "winfo_class") else ""
    return name in ("Entry", "TEntry", "Text", "TCombobox", "Listbox")


class MediaKeyListener:
    """Background RegisterHotKey loop. No-op off Windows."""

    def __init__(self):
        self._thread = None
        self._thread_id = None
        self._stop = threading.Event()
        self._callback = None
        self.available = False

    def start(self, callback):
        self.stop()
        self._callback = callback
        self._stop.clear()
        if sys.platform != "win32":
            self.available = False
            return False
        self._thread = threading.Thread(target=self._run, name="uf-media-keys", daemon=True)
        self._thread.start()
        return True

    def stop(self):
        self._stop.set()
        thread_id = self._thread_id
        if sys.platform == "win32" and thread_id:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
        self._thread = None
        self._thread_id = None
        self.available = False

    def _run(self):
        try:
            import ctypes
            from ctypes import wintypes
        except Exception:
            return
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        registered = []
        try:
            for hotkey_id, vk, _action in MEDIA_KEYS:
                if user32.RegisterHotKey(None, hotkey_id, MOD_NOREPEAT, vk):
                    registered.append(hotkey_id)
            self.available = bool(registered)
            msg = wintypes.MSG()
            while not self._stop.is_set():
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result == 0 or result == -1:
                    break
                if msg.message == WM_HOTKEY:
                    action = next((name for hid, _vk, name in MEDIA_KEYS if hid == msg.wParam), None)
                    if action and self._callback:
                        try:
                            self._callback(action)
                        except Exception:
                            pass
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            for hotkey_id in registered:
                try:
                    user32.UnregisterHotKey(None, hotkey_id)
                except Exception:
                    pass
            self.available = False
