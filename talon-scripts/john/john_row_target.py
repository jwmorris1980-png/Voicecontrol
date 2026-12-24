import subprocess
from pathlib import Path
from talon import Module

mod = Module()
_worker = None

@mod.action_class
class RowActions:
    def john_stop_seek():
        """Stop a running row search."""
        if _worker and _worker.poll() is None:
            _worker.terminate()

    def john_seek_upload():
        """Follow the pointer row to the right, checking after each scroll."""
        global _worker
        if _worker is None or _worker.poll() is not None:
            home = Path.home()
            _worker = subprocess.Popen([
                str(home / "AppData/Local/Programs/Python/Python311/pythonw.exe"),
                str(home / "Voicecontrol/helpers/row_target.py"), "--seek"])

    def john_find_row_upload():
        """Point to the Upload control on the mouse row without clicking."""
        global _worker
        if _worker is None or _worker.poll() is not None:
            home = Path.home()
            _worker = subprocess.Popen([
                str(home / "AppData/Local/Programs/Python/Python311/pythonw.exe"),
                str(home / "Voicecontrol/helpers/row_target.py")])
