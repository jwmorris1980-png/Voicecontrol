"""Standalone Talon bindings. Omit if the full personal Talon config is installed."""
import os
import subprocess
from talon import Module, actions, ctrl, ui, app

mod = Module()

@mod.action_class
class VoiceBindings:
    def john_personal_site(url: str):
        """Open a URL using the configured personal Chrome profile."""
        subprocess.Popen([r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                          "--profile-directory=Default", url])

    def john_focus_chrome():
        """Open a new tab in personal Chrome."""
        actions.user.john_personal_site("chrome://newtab/")

    def john_focus_app(key: str):
        """Focus an installed desktop app."""
        for candidate in ui.apps(background=False):
            if key == (candidate.name or "").lower():
                candidate.focus()
                return
        if key == "discord":
            os.startfile("discord://-/channels/@me")
        else:
            app.notify("Start the application first")

    def john_scroll_area(x: int, from_right: int, amount: int):
        """Scroll part of the active window."""
        r = ui.active_window().rect
        ctrl.mouse_move(r.x + (r.width-x if from_right else x), r.y+r.height//2)
        actions.mouse_scroll(y=amount)
