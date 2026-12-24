"""On-demand pointer targeting. No screenshot or text is saved."""
import ctypes
from ctypes import wintypes as wt
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path.home() / 'AppData/Local/VoiceRowOCR'))
u = ctypes.windll.user32
u.GetForegroundWindow.restype = wt.HWND
u.WindowFromPoint.restype = wt.HWND
u.GetAncestor.restype = wt.HWND
u.GetAncestor.argtypes = [wt.HWND, wt.UINT]


def accessible(control, y):
    for _ in range(10):
        if not control:
            return None
        if control.ControlTypeName in ('DataItemControl', 'ListItemControl') or (
                getattr(control, 'AriaRole', '') == 'row'):
            break
        control = control.GetParentControl()
    else:
        return None
    rect = control.BoundingRectangle
    if not rect.top <= y < rect.bottom or rect.bottom - rect.top > 150:
        return None
    pending = [control]
    hits = set()
    for _ in range(250):
        if not pending:
            return hits or None
        item = pending.pop()
        if item.ControlTypeName in ('ButtonControl', 'HyperlinkControl'):
            if item.Name.strip().lower() == 'upload' and not item.IsOffscreen:
                r = item.BoundingRectangle
                hits.add(((r.left+r.right)//2, (r.top+r.bottom)//2))
        else:
            pending.extend(item.GetChildren())
    return set()


_ocr = None

def visual(image, left, top, y):
    global _ocr
    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    if _ocr is None:
        _ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    lines, _ = _ocr(
        np.array(image.convert('RGB'))[:, :, ::-1].copy(), use_cls=False)
    hits = set()
    for box, label, score in lines or []:
        x, cy = np.mean(box, axis=0)
        if label.strip().lower() == 'upload' and abs(top+cy-y) <= 13:
            if score < .85:
                return None
            hits.add((left+round(float(x)), top+round(float(cy))))
    return hits


def cursor():
    p = wt.POINT()
    u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def seek(grab, detect, valid, scroll, steps):
    previous = None
    for index in range(steps+1):
        if not valid():
            break
        image = grab()
        pixels = image.tobytes()
        if pixels == previous:
            break
        hits = detect(image)
        if hits is None or not valid() or pixels != grab().tobytes():
            break
        if hits:
            return hits
        if index < steps and valid():
            previous = pixels
            scroll()
    return set()


def main():
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    hwnd = u.GetForegroundWindow()
    x, y = cursor()
    def valid(a, b):
        return (not (Path.home() / 'Voicecontrol/talon-manual-pause.flag').exists()
                and hwnd == u.GetForegroundWindow() and cursor() == (x, y)
                and u.GetAncestor(u.WindowFromPoint(wt.POINT(a,b)), 2) == hwnd)
    if not valid(x, y):
        return False
    import uiautomation as auto
    if not valid(x, y):
        return False
    try:
        hits = accessible(auto.ControlFromPoint(x, y), y)
    except Exception:
        hits = None
    if hits is None:
        from PIL import ImageGrab
        r = wt.RECT()
        if not u.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r)) or not valid(x,y):
            return False
        box = (r.left, max(y-40,r.top), r.right, min(y+40,r.bottom))
        def grab():
            return ImageGrab.grab(bbox=box, all_screens=True)
        def right():
            u.mouse_event(0x1000, 0, 0, 360, 0)
            time.sleep(.45)
        hits = seek(grab, lambda image: visual(image, box[0], box[1], y),
                    lambda: valid(x,y), right, 5 if '--seek' in sys.argv else 0)
    if len(hits) != 1:
        return False
    point = next(iter(hits))
    return valid(*point) and u.SetCursorPos(*point)


if __name__ == '__main__':
    import winsound
    try:
        success = main()
    except Exception:
        success = False
    winsound.Beep(950 if success else 320, 150)
