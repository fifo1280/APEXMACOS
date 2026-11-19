import os
import sys
from PIL import ImageFont

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
WIN = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_c = {}


def _cands(kind, bold, light=False):
    if kind == "serif":
        c = [os.path.join(FONT_DIR, "LiberationSerif-Bold.ttf" if bold else "LiberationSerif-Regular.ttf"),
             os.path.join(WIN, "timesbd.ttf" if bold else "times.ttf")]
    else:
        c = [os.path.join(FONT_DIR, "LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf"),
             os.path.join(FONT_DIR, "Roboto-Bold.ttf" if bold else "Roboto-Regular.ttf"),
             os.path.join(FONT_DIR, "Inter-Bold.otf" if bold else "Inter-Regular.otf")]
    c.append(os.path.join(FONT_DIR, "DejaVuSerif-Bold.ttf" if (kind == "serif" and bold) else "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"))
    return c


def font(size, bold=False, cond=False, serif=False, light=False):
    k = (size, bold, serif, light)
    if k not in _c:
        f = None
        for p in _cands("serif" if serif else "sans", bold, light):
            try:
                f = ImageFont.truetype(p, size)
                break
            except Exception:
                continue
        _c[k] = f or ImageFont.load_default()
    return _c[k]
