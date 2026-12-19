"""The version the browser checks to reload itself when the app changes (public/js/vibe_auto_refresh.js)."""
import frappe


@frappe.whitelist(methods=["GET"])
def app_version():
    """A number that changes whenever this app's scripts or code change. The browser asks for it now and then and reloads
    itself when it differs, so a screen never keeps running old code."""
    import os
    import time

    cached = getattr(frappe.local, "_vibe_ver", None) or _VER_CACHE
    if cached and time.time() - cached[0] < 3:
        return cached[1]
    root = os.path.dirname(os.path.dirname(__file__))
    newest = 0
    for folder, _dirs, files in os.walk(root):
        if "__pycache__" in folder or "node_modules" in folder:
            continue
        for f in files:
            if f.endswith((".js", ".py", ".css", ".json")):
                try:
                    newest = max(newest, int(os.path.getmtime(os.path.join(folder, f))))
                except OSError:
                    pass
    _VER_CACHE[:] = [time.time(), str(newest)]
    return str(newest)


_VER_CACHE = []
