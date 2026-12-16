"""Palubní počítač APEX (řidičský terminál) – obrazovky podle fotografií z kabiny.
Vykresluje se do 800x450 RGB pole (PIL) a obsluhuje se myší (dotyk) nebo klávesnicí."""
import math
import datetime as dt
import numpy as np
from PIL import Image, ImageDraw
from .fonts import font as _font

S = 2          # vykreslování ve dvojnásobném rozlišení (ostrý obraz i na velkém monitoru)


class FontS:
    def __init__(self, real):
        self.real = real

    def getlength(self, t):
        return self.real.getlength(t) / S


_DV = {}


def font(size, bold=False, cond=False, serif=False, light=False):
    """Bezpatkové písmo DejaVu Sans jako na skutečném APEXu (hodiny a datum zůstávají patkové)."""
    px = max(1, int(round(size * S)))
    if serif:
        return FontS(_font(px, bold, cond, serif, light))
    k = (px, bold)
    if k not in _DV:
        import os
        from PIL import ImageFont
        fd = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
        try:
            _DV[k] = ImageFont.truetype(os.path.join(fd, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), px)
        except Exception:
            _DV[k] = _font(px, bold, cond, serif, light)
    return FontS(_DV[k])


# noční zobrazení jako na skutečném APEXu: černé pozadí, jantarové písmo a ikony
N_BG = (6, 6, 6)
N_FIELD = (22, 20, 18)
N_AMB = (255, 168, 66)
N_LINE = (120, 72, 24)


class SD:
    """Obálka ImageDraw: souřadnice zadáváme v logických 800x450, kreslí se S-krát větší."""
    def __init__(self, d, img=None, night=False):
        self.d = d
        self.img = img
        self.night = night
        self.ctx = None          # None | 'dim' (tlačítka: stejné barvy, ztmavené) | 'raw' | 'amber' (ikony)

    def _c(self, c, text=False, line=False):
        """Noční zobrazení rovnou při kreslení: černé pozadí, jantarový text, barevná tlačítka ztlumená."""
        if not self.night or c is None or isinstance(c, str):
            return c
        r, g, b = c[0], c[1], c[2]
        if self.ctx == 'raw':
            return c
        mx, mn = max(r, g, b), min(r, g, b)
        L = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
        if self.ctx == 'dim' or (mx and (mx - mn) / mx > 0.30):
            return (int(r * 0.8), int(g * 0.8), int(b * 0.8))
        if self.ctx == 'amber':
            return N_AMB if L < 0.5 else N_BG
        if text:
            return N_AMB
        if line and L >= 0.32:
            return N_LINE
        if L >= 0.85:
            return N_FIELD
        if L >= 0.32:
            return N_BG
        return c

    @staticmethod
    def _sc(v):
        if isinstance(v, (int, float)):
            return v * S
        return type(v)(SD._sc(x) for x in v) if isinstance(v, tuple) else [SD._sc(x) for x in v]

    def _noline(self, fill, outline):
        """Noc: tmavá políčka bez černého rámečku."""
        return self.night and outline is not None and fill is not None and not isinstance(fill, str) and self._c(fill) == N_FIELD

    def rectangle(self, xy, fill=None, outline=None, width=1):
        if self._noline(fill, outline):
            outline = None
        self.d.rectangle(self._sc(xy), fill=self._c(fill), outline=self._c(outline, line=True), width=max(1, int(width * S)))

    def rounded_rectangle(self, xy, radius=0, fill=None, outline=None, width=1):
        if self._noline(fill, outline):
            outline = None
        self.d.rounded_rectangle(self._sc(xy), radius=radius * S, fill=self._c(fill), outline=self._c(outline, line=True), width=max(1, int(width * S)))

    def ellipse(self, xy, fill=None, outline=None, width=1):
        self.d.ellipse(self._sc(xy), fill=self._c(fill), outline=self._c(outline, line=True), width=max(1, int(width * S)))

    def line(self, xy, fill=None, width=1):
        self.d.line(self._sc(xy), fill=self._c(fill, line=True), width=max(1, int(width * S)))

    def polygon(self, xy, fill=None, outline=None):
        self.d.polygon(self._sc(xy), fill=self._c(fill), outline=self._c(outline))

    def arc(self, xy, start, end, fill=None, width=1):
        self.d.arc(self._sc(xy), start, end, fill=self._c(fill, line=True), width=max(1, int(width * S)))

    def text(self, xy, text, font=None, fill=None, anchor=None):
        fill = self._c(fill, text=True)
        if anchor:
            self.d.text(self._sc(xy), text, font=font.real, fill=fill, anchor=anchor)
        else:
            self.d.text(self._sc(xy), text, font=font.real, fill=fill)

    def bevel(self, rect, fill, radius=4, border=None, pressed=False):
        """3D tlačítko: stín, přechod (světlejší nahoře), zvýrazněná horní/levá a tmavší dolní/pravá hrana."""
        fill = self._c(fill)
        border = self._c(border) if border else border
        x0, y0, x1, y1 = [int(round(v * S)) for v in rect]
        w, h = x1 - x0, y1 - y0
        r = int(radius * S)
        sh = int(2.2 * S)
        base = np.array(fill, dtype=np.float32)
        # stín
        if self.img is not None:
            m = Image.new("L", (w, h), 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=255)
            shadow = Image.new("RGB", (w, h), (0, 0, 0) if self.night else (105, 107, 105))
            self.img.paste(shadow, (x0, y0 + sh), m)
            t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
            top = np.clip(base * 1.04 + 16, 0, 255)
            bot = np.clip(base * 0.89 - 4, 0, 255)
            if pressed:
                top, bot = bot, top
            g = top * (1 - t) + bot * t
            g = np.broadcast_to(g, (h, w, 3)).astype(np.uint8).copy()
            hi = tuple(int(min(255, v * 0.3 + 255 * 0.7)) for v in fill)
            lo = tuple(int(v * 0.4) for v in fill)
            if self.night:
                hi = tuple(int(min(255, v * 1.8 + 40)) for v in fill)
                if border is None and fill == N_FIELD:
                    border = N_LINE
            bw = max(1, S)                              # šířka obrysu
            bw2 = max(1, int(1.6 * S))                  # šířka světlé/tmavé hrany
            # hrany jako pásy uvnitř obrysu; v rozích se dělí diagonálně (žádné „zoubky“)
            e1 = Image.new("L", (w, h), 0)
            ImageDraw.Draw(e1).rounded_rectangle((bw, bw, w - 1 - bw, h - 1 - bw), radius=max(0, r - bw), fill=255)
            e1 = np.array(e1) > 0
            def shift(a_, dx, dy):
                o = np.zeros_like(a_)
                ys, xs = slice(max(dy, 0), h + min(dy, 0)), slice(max(dx, 0), w + min(dx, 0))
                yd, xd = slice(max(-dy, 0), h + min(-dy, 0)), slice(max(-dx, 0), w + min(-dx, 0))
                o[ys, xs] = a_[yd, xd]
                return o
            band_hi = e1 & ~shift(e1, bw2, bw2)
            band_lo = e1 & ~shift(e1, -bw2, -bw2)
            yy, xx = np.mgrid[0:h, 0:w]
            dt, db = np.minimum(yy, xx), np.minimum(h - 1 - yy, w - 1 - xx)
            g[band_hi & (dt <= db)] = hi
            g[band_lo & (db < dt)] = lo
            self.img.paste(Image.fromarray(g, "RGB"), (x0, y0), m)
            ImageDraw.Draw(self.img).rounded_rectangle((x0, y0, x1 - 1, y1 - 1), radius=r, outline=border or lo, width=bw)

W, H = 800, 450

GREY_BG = (140, 142, 140)
LIGHT = (200, 200, 198)
WHITE = (246, 246, 244)
FIELD = (240, 240, 238)
RED = (232, 40, 32)
ORANGE = (246, 150, 30)
GREEN = (30, 220, 40)
YELLOW = (236, 226, 0)
DARK = (30, 30, 34)
BTN = (226, 226, 224)

MANUAL_MSGS = ["0 - ................", "1 - ceka na odjezd", "2 - nastup predem", "3 - preprava psu",
               "4 - kapesni kradeze", "5 - technicka zavada", "6 - spatna prujezd.", "7 - klimat. podminky",
               "8 - po objizd. trase", "9 - cekani vyhybna", "10 - prest. do voz.", "11 - vystup predem",
               "12 - vyluka", "13 - nehoda na trati", "14 - zpozdeni spoje", "15 - konecna, vystupte"]
MANUAL_TEXTS = [None, "Čekáme na odjezd.", "Nastupujte předními dveřmi.", "Přeprava psů.",
              "Pozor na kapesní krádeže.", "Z technických důvodů je spoj zdržen.", "Špatná průjezdnost.",
              "Vzhledem ke klimatickým podmínkám je spoj zdržen.", "Spoj jede po objízdné trase.",
              "Čekáme na výhybně.", "Přestup do vozu.", "Vystupujte předními dveřmi.", "Výluka.",
              "Nehoda na trati.", "Spoj je zpožděn.", "Konečná zastávka, prosíme vystupte."]
PHONES = ["POLICIE CR            - 158", "ZACHRANNA SLUZBA - 155", "HASICI                    - 150",
          "MESTSKA POLICIE   - 156", "DISPECINK TRAM     - 485 344 192", "DISPECINK BUS       - 485 344 193",
          "INFOCENTRUM         - 485 344 183"]


def dev_text(sec):
    if sec is None:
        return "+59:59"
    sg = "-" if sec < 0 else "+"
    a = int(min(abs(sec), 59 * 60 + 59))
    return f"{sg}{a // 60:02d}:{a % 60:02d}"


class Apex:
    def __init__(self, slave=False, evc="0057"):
        self.slave = slave
        self.evc = evc
        self.screen = 'main'
        self.buttons = []
        self.service_code = "910"
        self.typ = "1"
        self.fields = {"sluzba": "910", "typ": "1"}
        self.field_sel = 0     # 0 = služba, 1 = typ JŘ
        self.cursor = 0
        self.alarm = None      # (h, m) nebo None
        self.alarm_buf = ["", ""]
        self.alarm_sel = 0
        self.alarm_ringing = 0.0
        self.tbuf = ["", "", ""]      # nastavení času simulace (hod, min, sek)
        self.tsel = 0
        self.cb_time = None
        self.announcer_mode = "den"
        self.auto = True
        self.skipmode = False
        self.logged = False
        self.driver_name = ''
        self.lf = {'evc': '', 'heslo': '', 'kod': ''}
        self.login_sel = 1
        self.night = False
        self.brightness = 0.8
        self.scroll = {'phone': 0, 'manual': 0}
        self.skipped = set()
        self.msg = ""
        self.msg_t = 0.0
        self.announce_flash = 0.0
        self.ring = None       # překryv budíku: dict(title, lines)
        self.ring_t = 0.0
        self.dirty = True
        self.info = dict(target="", next_stop="", dep="00:00", line_txt="910/910", dev=None, clock="00:00:00",
                         date="", stops=[], service_text="Žádný služební text.", active=False)
        # callbacky nastavuje aplikace
        self.cb_service = None     # (code, typ) -> (ok, msg)
        self.cb_login = None
        self.cb_stext = None
        self.cb_stext_name = None
        self.stext_cur = dict(linka='', kod='')
        self.sf = dict(linka='', kod='')
        self.stext_sel = 0
        self.cb_logout = None
        self.cb_step = None
        self.cb_announce = None
        self.cb_alarm = None
        self.cb_skip = None
        self.cb_autologin = None
        self.cb_evc = None
        self.auto_on = False
        self.echo_on = False
        self.cb_echo = None
        self.evcbuf = ""
        self.last_img = None

    # ------------------------------------------------------------------
    def flash(self, text, t=2.5, force=False):
        """Hlášky v rámečku se nezobrazují; jen chyby přihlášení (force=True)."""
        if not force:
            return
        self.msg = text
        self.msg_t = t
        self.dirty = True

    def tick(self, dt_):
        if self.ring:
            self.ring_t += dt_
        if self.msg_t > 0:
            self.msg_t -= dt_
            if self.msg_t <= 0:
                self.msg = ""
                self.dirty = True
        if self.announce_flash > 0:
            self.announce_flash -= dt_
            if self.announce_flash <= 0:
                self.dirty = True

    # ------------------------------------------------------------------
    def _btn(self, d, rect, label, fill=BTN, fg=DARK, action=None, fsize=24, icon=None, border=None, bold=False, flat=False):
        x0, y0, x1, y1 = rect
        mx_, mn_ = max(fill[:3]), min(fill[:3])
        d.ctx = 'dim' if (mx_ and (mx_ - mn_) / mx_ > 0.30) else None       # barevná tlačítka: ve dne stejné, v noci ztmavená
        if flat:
            d.rectangle(rect, fill=fill, outline=border or (110, 110, 110), width=2)
        else:
            d.bevel(rect, fill, radius=4, border=border)
        f = font(fsize, bold=bold)
        cy = (y0 + y1) / 2
        if icon == 'door':
            ih = min(y1 - y0 - 18, 40)
            ix, iy = x0 + 12, cy - ih / 2
            self._door_icon(d, ix, iy, ih)
            if label:
                tx0 = ix + ih * 0.95 + 6
                d.text((tx0 + 2, cy), label, font=f, fill=fg, anchor='lm')
        elif label:
            d.text(((x0 + x1) / 2, cy), label, font=f, fill=fg, anchor='mm')
        d.ctx = None
        if action is not None and not self.slave:
            self.buttons.append((rect, action))

    def _btn_content(self, d, rect, label, fg, icon, sl):
        """Společný obsah tlačítek Menu a Vyhlaš: ikona vlevo (stejná velikost i místo) a text na stejné pozici."""
        x0, y0, x1, y1 = rect
        cy = (y0 + y1) / 2
        ix = x0 + 18                                   # ikona 40×34, stejné místo u obou tlačítek
        iy = cy - 17
        if icon == 'menu':
            # okénko s titulkem, bílá plocha a zelená šipka nahoru vpravo dole
            d.rectangle((ix, iy + 2, ix + 38, iy + 32), fill=(246, 248, 250), outline=(176, 184, 196), width=1.6)
            d.rectangle((ix + 1, iy + 3, ix + 37, iy + 9), fill=(198, 208, 224))
            d.line((ix + 3, iy + 12, ix + 30, iy + 12), fill=(220, 226, 234), width=1)
            gc = (110, 200, 60) if not sl else fg
            d.polygon([(ix + 25, iy + 36), (ix + 33, iy + 36), (ix + 33, iy + 29), (ix + 37, iy + 29), (ix + 29, iy + 20), (ix + 21, iy + 29), (ix + 25, iy + 29)], fill=gc)
        else:
            # reproduktor 1:1 podle skutečného APEXu: krabička s tlustou pravou stranou, kužel a svislá elipsa (membrána) s tečkou
            import math
            W_, H_ = 35.0, 41.0
            ox, oy = ix + 1, cy - H_ / 2

            def P(u, v):
                return (ox + u * W_, oy + v * H_)

            def seg(pts, w):
                for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                    d.line((xa, ya, xb, yb), fill=fg, width=w)
            seg([P(.33, .29), P(.0, .29), P(.0, .69), P(.33, .69)], 2.4)       # krabička
            seg([P(.33, .27), P(.33, .71)], 4.8)                                # tlustá pravá hrana krabičky
            seg([P(.33, .32), P(.84, .01)], 2.3)                                # horní hrana kužele
            seg([P(.33, .68), P(.84, .99)], 2.3)                                # dolní hrana kužele
            el = [P(.83 + .18 * math.cos(t), .5 + .5 * math.sin(t)) for t in [i * 2 * math.pi / 40 for i in range(41)]]
            seg(el, 2.3)                                                        # membrána
            dot = [P(.73 + .035 * math.cos(t), .5 + .03 * math.sin(t)) for t in [i * 2 * math.pi / 12 for i in range(13)]]
            seg(dot, 1.8)                                                       # tečka uprostřed
            for tdeg in (-68, -34, 0, 34, 68):                                  # 5 čárek – z otvoru reproduktoru jde zvuk na všechny strany
                t = math.radians(tdeg)
                px_, py_ = P(.83 + .18 * math.cos(t), .5 + .5 * math.sin(t))   # bod na okraji membrány
                nx, ny = math.cos(t) / (.18 * W_), math.sin(t) / (.5 * H_)       # směr ven od elipsy
                nl = math.hypot(nx, ny); nx, ny = nx / nl, ny / nl
                r0, r1 = 5.0, 12.0
                d.line((px_ + nx * r0, py_ + ny * r0, px_ + nx * r1, py_ + ny * r1), fill=fg, width=2.2)
        d.text((x0 + 124, cy), label, font=font(25, bold=True), fill=fg, anchor='mm')
        d.ctx = None

    def _framed(self, d, rect, fill, action):
        """Menu, Vyhlaš: vnější bílý rámeček hranatý, vnitřní plocha jen nepatrně zaoblená."""
        x0, y0, x1, y1 = rect
        d.ctx = 'raw'
        if d.night:
            d.rectangle(rect, fill=N_LINE, outline=N_LINE, width=1)                  # noc: jantarový rámeček
        else:
            d.rectangle(rect, fill=(255, 255, 255), outline=(235, 235, 235), width=1)
        d.ctx = 'dim'
        d.rounded_rectangle((x0 + 4, y0 + 4, x1 - 4, y1 - 4), radius=2, fill=fill)
        if action is not None and not self.slave:
            self.buttons.append((rect, action))

    def _door_icon(self, d, x, y, h):
        fr = (150, 152, 154)
        d.rectangle((x, y, x + h * 0.42, y + h), fill=(196, 198, 200), outline=fr, width=2)          # zárubeň
        d.polygon([(x + h * 0.06, y + h * 0.08), (x + h * 0.30, y + h * 0.16), (x + h * 0.30, y + h * 0.94), (x + h * 0.06, y + h * 0.92)], fill=(104, 106, 108))  # křídlo
        d.line((x - 1, y + h, x + h * 0.5, y + h), fill=fr, width=2)
        cy = y + h * 0.5
        d.line((x + h * 0.92, cy, x + h * 0.36, cy), fill=RED, width=3)
        d.polygon([(x + h * 0.26, cy), (x + h * 0.46, cy - h * 0.15), (x + h * 0.46, cy + h * 0.15)], fill=RED)

    def _esc_btn(self, d, rect):
        self._btn(d, rect, "esc", fill=YELLOW, fg=(170, 80, 10), action=('esc',), icon='door', fsize=20)

    def _tri(self, d, rect, direction, fg=DARK, on_color=False):
        if d.night and not on_color:
            fg = N_AMB
            d.ctx = 'raw'
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        s = min(x1 - x0, y1 - y0) * 0.28
        if direction == 'l':
            pts = [(cx + s, cy - s * 1.2), (cx + s, cy + s * 1.2), (cx - s, cy)]
        elif direction == 'r':
            pts = [(cx - s, cy - s * 1.2), (cx - s, cy + s * 1.2), (cx + s, cy)]
        elif direction == 'u':
            pts = [(cx - s * 1.2, cy + s), (cx + s * 1.2, cy + s), (cx, cy - s)]
        else:
            pts = [(cx - s * 1.2, cy - s), (cx + s * 1.2, cy - s), (cx, cy + s)]
        d.polygon(pts, fill=fg)
        if d.ctx == 'raw':
            d.ctx = None

    def _chev(self, d, rect, direction, fg=(30, 30, 34)):
        """Tenká šipka (chevron) ^ / v jako u posuvníku na skutečném APEXu."""
        if d.night:
            fg = N_AMB
            d.ctx = 'raw'
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        w_, h_ = 17, 8
        if direction == 'u':
            pts = [(cx - w_, cy + h_ / 2), (cx, cy - h_ / 2), (cx + w_, cy + h_ / 2)]
        else:
            pts = [(cx - w_, cy - h_ / 2), (cx, cy + h_ / 2), (cx + w_, cy - h_ / 2)]
        d.line(pts[0] + pts[1], fill=fg, width=3)
        d.line(pts[1] + pts[2], fill=fg, width=3)
        if d.ctx == 'raw':
            d.ctx = None

    def _ring_overlay(self, d):
        """Zvonící budík: malé okno s barevným budíčkem a jediným nápisem; potvrzuje se klepnutím."""
        blink = True                                   # bez blikání
        bg = (255, 214, 30)
        x0, y0, x1, y1 = 250, 160, 550, 290
        d.rectangle((x0 + 5, y0 + 6, x1 + 5, y1 + 6), fill=(60, 60, 58))
        d.rectangle((x0, y0, x1, y1), fill=bg, outline=(30, 30, 30), width=4)
        k_ = (30, 30, 30)
        cx, cy, r = x0 + 60, y0 + 58, 30
        for sx in (-1, 1):                                             # zvonky
            bx, by, br = cx + sx * 0.72 * r, cy - 0.82 * r, 0.36 * r
            d.ellipse((bx - br, by - br, bx + br, by + br), fill=(200, 30, 30), outline=k_, width=2)
        d.line((cx - 0.7 * r, cy + 0.9 * r, cx - 0.95 * r, cy + 1.3 * r), fill=k_, width=4)
        d.line((cx + 0.7 * r, cy + 0.9 * r, cx + 0.95 * r, cy + 1.3 * r), fill=k_, width=4)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(215, 35, 35), outline=k_, width=3)
        d.ellipse((cx - 0.8 * r, cy - 0.8 * r, cx + 0.8 * r, cy + 0.8 * r), fill=(255, 255, 245), outline=k_, width=2)
        for n in range(12):
            a_ = n * math.pi / 6
            d.line((cx + 0.62 * r * math.sin(a_), cy - 0.62 * r * math.cos(a_), cx + 0.72 * r * math.sin(a_), cy - 0.72 * r * math.cos(a_)), fill=k_, width=2)
        d.line((cx, cy, cx, cy - 0.5 * r), fill=k_, width=3)
        d.line((cx, cy, cx + 0.36 * r, cy + 0.16 * r), fill=k_, width=3)
        d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=k_)
        tx = x0 + 118
        maxw = x1 - tx - 14
        t_ = (self.ring or {}).get('title', 'Budík')
        size = 22
        f_ = font(size, bold=True)
        while size > 14 and f_.getlength(t_) > maxw:
            size -= 1
            f_ = font(size, bold=True)
        d.text((tx, (y0 + y1) / 2), t_, font=f_, fill=k_, anchor='lm')

    # ------------------------------------------------------------------
    def render(self):
        self.buttons = []
        img = Image.new("RGB", (W * S, H * S), N_BG if self.night else GREY_BG)
        d = SD(ImageDraw.Draw(img), img, night=self.night)
        sc = self.screen
        if sc in ('main', 'menu', 'menu2', 'announcer', 'version', 'skip', 'bright'):
            self._main(d)
        if sc == 'menu':
            self._menu(d)
        elif sc == 'menu2':
            self._menu2(d)
        elif sc == 'params':
            self._numpad_screen(d, "Nastavení základních parametrů jízdy", LIGHT, params=True)
        elif sc == 'login':
            self._numpad_screen(d, "Otevření odpočtu – přihlášení", LIGHT, params='login')
        elif sc == 'alarm':
            self._numpad_screen(d, "Nastavení budíku", (86, 90, 88), params=False)
        elif sc == 'timeset':
            self._numpad_screen(d, "Nastavení času simulace", (86, 90, 88), params='time')
        elif sc == 'settings':
            self._settings(d)
        elif sc == 'evcset':
            self._numpad_screen(d, "Evidenční číslo vozu", (86, 90, 88), params='evc')
        elif sc == 'phone':
            self._phone(d)
        elif sc == 'announcer':
            self._announcer(d)
        elif sc == 'version':
            self._popup(d, "Verze prog. a dat", ["APEX – simulace palubního počítače", "Autor: fifo1280", "Neoficiální fanouškovský projekt, bez vazby na DPMLJ ani APEX.", "Data JŘ: DPMLJ (GTFS) " + str(self.info.get('tt_source', ''))[:24], "Hlášení: nahrávky DPMLJ"], size=21)
        elif sc == 'service_text':
            self._numpad_screen(d, "Služební text", LIGHT, params='stext')
        elif sc == 'skip':
            self._skip(d)
        elif sc == 'bright':
            self._bright(d)
        if self.msg:
            f = font(24, bold=True)
            lines = self._wrap(self.msg, 38)[:4]
            tw = max(f.getlength(x) for x in lines)
            h_ = 20 + 32 * len(lines)
            y0 = 215 - h_ / 2
            d.rectangle((W / 2 - tw / 2 - 20, y0, W / 2 + tw / 2 + 20, y0 + h_), fill=(255, 250, 200), outline=(60, 60, 60), width=3)
            for n, ln in enumerate(lines):
                d.text((W / 2 - f.getlength(ln) / 2, y0 + 12 + n * 32), ln, font=f, fill=(150, 20, 20))
        if self.ring:
            self._ring_overlay(d)
        arr = np.asarray(img)
        k = 0.35 + 0.65 * self.brightness
        if self.night:
            k *= 1.0
        if k < 0.999:
            arr = np.clip(np.arange(256) * k, 0, 255).astype(np.uint8)[arr]
        self.last_img = arr
        self.dirty = False
        return arr

    # ------------------------------------------------------------------
    def _field(self, d, rect, text, size=34, fg=DARK, fill=FIELD, align='left', clip=False):
        x0, y0, x1, y1 = rect
        d.rectangle(rect, fill=fill, outline=(120, 120, 120), width=2)
        f = font(size)
        maxw = (x1 - x0) - 20
        if clip:                                           # názvy zastávek: stejná velikost, co se nevejde, se uřízne
            while text and f.getlength(text) > maxw:
                text = text[:-1]
        else:
            while size > 18 and f.getlength(text) > maxw:
                size -= 1; f = font(size)
        if align == 'left':
            d.text((x0 + 10, (y0 + y1) / 2), text, font=f, fill=fg, anchor='lm')
        else:
            d.text(((x0 + x1) / 2, (y0 + y1) / 2), text, font=f, fill=fg, anchor='mm')

    def _main(self, d):
        info = self.info
        sl = self.slave
        lab = font(19)
        dk = (40, 40, 40)
        d.text((8, 7), "Cílová zastávka", font=lab, fill=dk)
        d.text((8, 121), "Příští zastávka", font=lab, fill=dk)
        tgt = "" if sl else info['target']
        nxt = "" if sl else info['next_stop']
        if not sl and not self.logged:
            tgt, nxt = "Odpočet uzavřen", "Nepřihlášen"
        # cíl i příští zastávka: stejná pevná velikost 42 (DejaVu), delší název se uřízne (bez zmenšování)
        self._field(d, (6, 31, 416, 106), tgt, 42, clip=True)
        self._field(d, (6, 144, 417, 218), nxt, 42, clip=True)
        if sl:
            self._field(d, (6, 236, 417, 310), "Terminál podřízený", 34, fill=(228, 228, 226))
        # ikony: signál, GPS, tramvaj
        d.ctx = 'amber'                                                # ikony signál/GPS jantarové (v noci)
        ic = (52, 52, 54) if not sl else (110, 110, 110)
        for i in range(5):                                             # signál: 5 zaoblených sloupků
            h_ = 6 + i * 5.5
            d.rounded_rectangle((447 + i * 6.6, 36 - h_, 451.4 + i * 6.6, 36), radius=1.2, fill=ic)
        gk_ = (30, 30, 30) if not sl else (110, 110, 110)
        d.ellipse((493, 8, 513, 28), outline=gk_, width=3)            # GPS špendlík
        d.polygon([(495, 22), (511, 22), (503, 36)], fill=gk_)
        d.ellipse((499, 13, 507, 21), fill=GREY_BG)
        d.ctx = 'amber' if d.night else 'raw'                         # tramvaj: v noci jantarová jako ostatní ikony
        # ikona tramvaje (boční pohled: sběrač, černé tělo s okénky, bílý a červený pruh)
        dk_ = (22, 22, 24) if not sl else (110, 110, 110)
        red_ = (214, 30, 40) if not sl else (140, 140, 140)
        d.line((458, 56, 463, 60), fill=dk_, width=2)
        d.line((463, 60, 466, 60), fill=dk_, width=2)
        d.polygon([(456, 62), (490, 62), (493, 80), (453, 80)], fill=dk_)
        d.polygon([(457.5, 64), (488.5, 64), (490.5, 78), (455.5, 78)], fill=(205, 206, 204))
        for n in range(4):                                             # menší počet svislých příček
            xx = 464 + n * 7.5
            d.rectangle((xx, 64, xx + 2, 78), fill=dk_)
        d.rectangle((454, 80, 492, 82.5), fill=(250, 250, 250))
        d.rounded_rectangle((453, 82.5, 493, 88), radius=2, fill=red_)
        d.ctx = None
        # hodiny (patkové písmo jako na fotce)
        d.rectangle((527, 12, 798, 87), fill=WHITE, outline=(100, 100, 100), width=1)
        f = font(62, serif=True)
        d.text((662, 50), info['clock'], font=f, fill=(20, 20, 20), anchor='mm')
        # budík (ikona jen při nastaveném budíku) + datum
        if self.alarm:
            d.ctx = 'amber'
            ac = (74, 76, 78)
            cx_, cy_, r_ = 542, 115, 17
            d.ellipse((cx_ - r_, cy_ - r_, cx_ + r_, cy_ + r_), outline=ac, width=2)
            d.arc((cx_ - 21, cy_ - 26, cx_ - 5, cy_ - 10), 150, 330, fill=ac, width=2)      # zvonky
            d.arc((cx_ + 5, cy_ - 26, cx_ + 21, cy_ - 10), 210, 390, fill=ac, width=2)
            d.line((cx_, cy_ - 22, cx_, cy_ - 19), fill=ac, width=2)
            d.line((cx_ - 11, cy_ + 14, cx_ - 15, cy_ + 22), fill=ac, width=2)             # nožičky
            d.line((cx_ + 11, cy_ + 14, cx_ + 15, cy_ + 22), fill=ac, width=2)
            d.line((cx_, cy_, cx_ - 3, cy_ - 9), fill=ac, width=1.6)                       # ručičky
            d.line((cx_, cy_, cx_ + 8, cy_ + 4), fill=ac, width=1.6)
            d.ctx = None
        f = font(32, serif=True)
        d.text((665, 106), info['date'], font=f, fill=(40, 40, 50), anchor='mm')
        # boxy
        d.text((436, 123), "Odjezd", font=lab, fill=dk)
        d.text((606, 123), "Služba/linka", font=lab, fill=dk)
        d.text((436, 227), "Odchylka", font=lab, fill=dk)
        d.text((606, 227), "Ev. číslo", font=lab, fill=dk)
        dis = (225, 225, 223)
        dep = "00:00" if sl else info['dep']
        self._field(d, (434, 145, 592, 218), dep, 45, align='center', fill=FIELD if not sl else dis, fg=DARK if not sl else (130, 130, 130))
        self._field(d, (604, 145, 782, 218), "910/910" if sl else info["line_txt"], 41, align='center', fill=FIELD if not sl else dis, fg=DARK if not sl else (130, 130, 130))
        dv = None if sl else info['dev']
        dcol = DARK
        self._field(d, (434, 248, 592, 320), dev_text(dv) if dv is not None else "", 45, align='center', fg=dcol if not sl else (130, 130, 130), fill=FIELD if not sl else dis)
        self._field(d, (605, 248, 783, 320), self.evc, 45, align='center')
        # tlačítka
        grey = (200, 200, 198)
        self._framed(d, (10, 342, 197, 424), grey if sl else ((190, 112, 40) if d.night else (206, 208, 204)), ('menu',))
        mfg = ((40, 22, 6) if d.night else (50, 50, 50)) if not sl else (130, 130, 130)
        self._btn_content(d, (10, 342, 197, 424), "Menu", mfg, "menu", sl)
        mc = RED
        uc = ORANGE if self.skipmode else RED
        if sl:
            mc = uc = grey
        self._btn(d, (220, 342, 317, 424), "", fill=mc, action=('step', -1), flat=True)
        self._tri(d, (220, 342, 317, 424), 'l', fg=(88, 26, 28), on_color=True)
        self._btn(d, (345, 342, 443, 424), "", fill=uc, action=('skipoff',) if self.skipmode else ('noop',), flat=True)
        self._tri(d, (345, 342, 443, 424), 'u', fg=(88, 26, 28), on_color=True)
        self._btn(d, (470, 342, 567, 424), "", fill=mc, action=('step', 1), flat=True)
        self._tri(d, (470, 342, 567, 424), 'r', fg=(88, 26, 28), on_color=True)
        vf = grey if sl else (WHITE if self.announce_flash > 0 else GREEN)
        vfg = (30, 80, 30) if not sl else (130, 130, 130)
        self._framed(d, (596, 342, 783, 424), vf, ('announce',))
        self._btn_content(d, (596, 342, 783, 424), "Vyhlaš", vfg, "speaker", sl)

    def _infobox(self, d):
        info = self.info
        d.rounded_rectangle((12, 204, 450, 326), radius=8, fill=(150, 152, 150), outline=(112, 114, 112), width=2)
        f1, f2 = font(21, bold=True), font(17)
        c1, c2 = (245, 245, 243), (225, 227, 225)
        if not self.logged:
            d.text((26, 222), "Odpočet je uzavřen", font=f1, fill=c1)
            d.text((26, 256), "Menu → Otevření odpočtu:", font=f2, fill=c2)
            d.text((26, 280), "ev. č. vozu · heslo · kód řidiče", font=f2, fill=c2)
            return
        d.text((26, 212), "Řidič: " + info.get('driver', ''), font=f1, fill=c1)
        if info.get('active'):
            d.text((26, 244), info.get('trip_txt', '')[:52], font=f2, fill=c2)
            d.text((26, 268), info.get('service_text', ''), font=f2, fill=c2)
            st = info.get('stats', {})
            d.text((26, 292), f"Ve voze: {info.get('pax', 0)} cestujících · přihlášen od {info.get('since', '')}", font=f2, fill=c2)
        else:
            d.text((26, 252), "Zadejte službu: Menu → Služba/Typ JŘ", font=f2, fill=c2)
            d.text((26, 280), f"Přihlášen od {info.get('since', '')} · vůz {self.evc}", font=f2, fill=c2)

    def _popup(self, d, title, lines, size=22):
        d.rectangle((95, 60, 705, 400), fill=(180, 180, 178), outline=(90, 90, 90), width=3)
        f = font(26)
        d.text((400 - f.getlength(title) / 2, 70), title, font=f, fill=(30, 30, 30))
        y = 130
        for ln in lines:
            for part in self._wrap(ln, 52):
                d.text((120, y), part, font=font(size), fill=(30, 30, 30))
                y += 32
        self._esc_btn(d, (115, 335, 330, 390))

    @staticmethod
    def _wrap(t, n):
        out = []
        while len(t) > n:
            k = t.rfind(' ', 0, n)
            k = k if k > 0 else n
            out.append(t[:k]); t = t[k:].lstrip()
        out.append(t)
        return out

    def _menu(self, d):
        d.rectangle((95, 40, 705, 410), fill=(176, 178, 176), outline=(90, 90, 90), width=3)
        f = font(26)
        d.text((400 - f.getlength("Menu") / 2, 48), "Menu", font=f, fill=(30, 30, 30))
        L = [("Služba/Typ JŘ", ('goto', 'params')), ("Uzavření odpočtu", ('close',)), ("Otevření odpočtu", ('open',))]
        fills = [BTN, BTN, BTN if self.logged else (196, 236, 196)]
        R = [("Telefon", ('goto', 'phone')), ("Budík", ('goto', 'alarm')), ("Další ...", ('goto', 'menu2'))]
        for i, (t, a) in enumerate(L):
            self._btn(d, (115, 95 + i * 78, 395, 160 + i * 78), t, fill=fills[i], action=a, fsize=24)
        self._esc_btn(d, (115, 95 + 3 * 78, 395, 160 + 3 * 78))
        for i, (t, a) in enumerate(R):
            self._btn(d, (410, 95 + i * 78, 690, 160 + i * 78), t, fill=BTN, action=a, fsize=24)

    def _menu2(self, d):
        d.rectangle((95, 40, 705, 410), fill=(176, 178, 176), outline=(90, 90, 90), width=3)
        f = font(26)
        d.text((400 - f.getlength("Menu 2") / 2, 48), "Menu 2", font=f, fill=(30, 30, 30))
        L = [("Verze prog. a dat", ('goto', 'version')), ("Služební text", ('goto', 'service_text')), ("Hlásič", ('goto', 'announcer'))]
        R = [("Vynechání zastávek", ('skipmode',)), ("Noční zobrazení", ('night',)), ("Nastavení jasu", ('goto', 'bright'))]
        for i, (t, a) in enumerate(L):
            self._btn(d, (115, 95 + i * 78, 395, 160 + i * 78), t, fill=BTN, action=a, fsize=24)
        for i, (t, a) in enumerate(R):
            self._btn(d, (410, 95 + i * 78, 690, 160 + i * 78), t, fill=BTN, action=a, fsize=24)
        self._esc_btn(d, (115, 95 + 3 * 78, 395, 160 + 3 * 78))

    def _settings(self, d):
        d.rectangle((95, 40, 705, 410), fill=(176, 178, 176), outline=(90, 90, 90), width=3)
        f = font(26)
        t_ = "Nastavení simulace"
        d.text((400 - f.getlength(t_) / 2, 48), t_, font=f, fill=(30, 30, 30))
        L = [("Čas simulace", ('goto', 'timeset')),
             ("Automatické přihlášení: " + ("ZAPNUTO" if self.auto_on else "VYPNUTO"), ('autologin_toggle',)),
             ("Evidenční číslo vozu: " + self.evc, ('goto', 'evcset')),
             ("Ozvěna hlášení: " + ("LEHKÁ" if self.echo_on else "VYPNUTO"), ('echo_toggle',))]
        for i, (t, a) in enumerate(L):
            fill = GREEN if ((i == 1 and self.auto_on) or (i == 3 and self.echo_on)) else BTN
            self._btn(d, (115, 92 + i * 62, 690, 144 + i * 62), t, fill=fill, action=a, fsize=22)
        self._esc_btn(d, (115, 92 + 4 * 62, 395, 144 + 4 * 62))

    def _numpad_screen(self, d, title, bg, params):
        d.rectangle((0, 0, W, H), fill=bg)
        dark = bg[0] < 120
        fg = (230, 230, 230) if dark else (30, 30, 40)
        f = font(26)
        d.text((400 - f.getlength(title) / 2 + 80, 18), title, font=f, fill=fg)
        lab = font(14)
        if params == 'login':
            labs = [("Ev. č. vozu", self.lf['evc']), ("Heslo", '•' * len(self.lf['heslo'])), ("Kód řidiče", self.lf['kod'])]
            for n, (lb, val) in enumerate(labs):
                y = 56 + n * 96
                d.text((20, y), lb, font=lab, fill=fg)
                rect = (14, y + 20, 200, y + 72)
                self._field(d, rect, val, 32)
                if self.login_sel == n:
                    d.rectangle(rect, outline=(20, 20, 220), width=4)
                    cx = 24 + font(32).getlength(val)
                    d.rectangle((cx + 2, y + 30, cx + 4, y + 62), fill=(20, 20, 220))
                self.buttons.append((rect, ('lfield', n)))
            d.text((14, 346), "Ent = další pole / přihlásit", font=font(14), fill=fg)
        elif params == 'time':
            for i_, lb in enumerate(("hod", "min", "sek")):
                x0 = 18 + i_ * 66
                d.text((x0 + 4, 70), lb, font=lab, fill=fg)
                self._field(d, (x0, 92, x0 + 58, 150), self.tbuf[i_].ljust(2, '_') if self.tbuf[i_] else "", 34, align='center')
                if self.tsel == i_:
                    d.rectangle((x0, 148, x0 + 58, 154), fill=(20, 20, 220))
                self.buttons.append(((x0, 92, x0 + 58, 150), ('tfield', i_)))
            d.text((20, 190), f"Teď: {self.info.get('clock', '')}", font=font(18), fill=fg)
            d.text((20, 230), "Ent = přetočit čas", font=font(15), fill=fg)
        elif params == 'evc':
            d.text((20, 70), "Ev. číslo", font=lab, fill=fg)
            rect = (14, 92, 190, 150)
            self._field(d, rect, self.evcbuf, 34, align='center')
            d.text((20, 190), f"Nyní: {self.evc}", font=font(18), fill=fg)
            d.text((20, 230), "Ent = uložit", font=font(15), fill=fg)
        elif params == 'stext':
            labs = [("Linka", self.sf['linka']), ("Kód cíle", self.sf['kod'])]
            for n, (lb, val) in enumerate(labs):
                y = 52 + n * 84
                d.text((16, y), lb, font=lab, fill=fg)
                rect = (14, y + 20, 226, y + 66)
                self._field(d, rect, val, 32)
                if self.stext_sel == n:
                    d.rectangle(rect, outline=(20, 20, 220), width=4)
                    cx = 24 + font(32).getlength(val)
                    d.rectangle((cx + 2, y + 28, cx + 4, y + 58), fill=(20, 20, 220))
                self.buttons.append((rect, ('sfield', n)))
            d.text((16, 232), "Ent – potvrdit · prázdné + Ent – zrušit", font=font(12), fill=fg)
        elif params:
            d.text((20, 62), "Služba", font=lab, fill=fg)
            self._field(d, (14, 82, 200, 142), self.fields['sluzba'], 34)
            d.text((20, 178), "Typ JŘ", font=lab, fill=fg)
            self._field(d, (14, 198, 200, 258), self.fields['typ'], 34)
            # kurzor
            sel = self.field_sel
            ytop = 82 if sel == 0 else 198
            txt = self.fields['sluzba' if sel == 0 else 'typ']
            fo = font(34)
            cpos = min(self.cursor, len(txt))
            x = 24 + fo.getlength(txt[:cpos])
            ch = txt[cpos:cpos + 1] or " "
            cw = fo.getlength(ch)
            d.rectangle((x, ytop + 8, x + max(cw, 14), ytop + 52), fill=(10, 10, 20))
            d.text((x, ytop + 11), ch, font=fo, fill=(250, 250, 250))
            self.buttons.append(((14, 82, 200, 142), ('field', 0)))
            self.buttons.append(((14, 198, 200, 258), ('field', 1)))
        else:
            d.text((22, 70), "hod", font=lab, fill=fg)
            d.text((86, 70), "min", font=lab, fill=fg)
            for i in range(2):
                x0 = 18 + i * 66
                self._field(d, (x0, 92, x0 + 58, 150), self.alarm_buf[i].ljust(2, '_') if self.alarm_buf[i] else "", 34, align='center')
                if self.alarm_sel == i:
                    d.rectangle((x0, 148, x0 + 58, 154), fill=(20, 20, 220))
                self.buttons.append(((x0, 92, x0 + 58, 150), ('afield', i)))
            if self.alarm:
                d.text((20, 190), f"Nastaveno: {self.alarm[0]:02d}:{self.alarm[1]:02d}", font=font(18), fill=fg)
            d.text((20, 230), "Hlášení: Odjezd ze zastávky", font=font(15), fill=fg)
        # numpad
        keys = [["1", "2", "3", ("l",), ("r",)], ["4", "5", "6", "Del", "esc"], ["7", "8", "9", "0", "Ent"]]
        x0, y0, bw, bh, gap = 238, 66, 100, 90, 8
        for r, row in enumerate(keys):
            for c, k in enumerate(row):
                rect = (x0 + c * (bw + gap), y0 + r * (bh + gap), x0 + c * (bw + gap) + bw, y0 + r * (bh + gap) + bh)
                if isinstance(k, tuple):
                    self._btn(d, rect, "", fill=(245, 245, 243), action=('pad', k[0]))
                    self._tri(d, rect, k[0])
                elif k == 'esc':
                    self._esc_btn(d, rect)
                elif k == 'Ent':
                    self._btn(d, rect, "Ent", fill=GREEN, fg=(30, 120, 30), action=('pad', 'ent'), fsize=24)
                elif k == 'Del':
                    self._btn(d, rect, "Del", fill=(245, 245, 243), action=('pad', 'del'), fsize=24)
                else:
                    self._btn(d, rect, k, fill=(245, 245, 243), action=('pad', k), fsize=28)

    def _phone_icon(self, d, x, y):
        """Telefon se sluchátkem a číselníkem (☎)."""
        d.ctx = 'amber'
        k = (22, 22, 24)
        d.polygon([(x + 2, y + 44), (x + 50, y + 44), (x + 42, y + 24), (x + 10, y + 24)], fill=k)
        d.rounded_rectangle((x, y + 40, x + 52, y + 50), radius=3, fill=k)
        d.ellipse((x + 15, y + 24, x + 37, y + 44), fill=(245, 245, 245))
        for n in range(8):
            a_ = n * math.pi / 4
            d.ellipse((x + 26 + 6.5 * math.cos(a_) - 1.4, y + 34 + 6.5 * math.sin(a_) - 1.4,
                       x + 26 + 6.5 * math.cos(a_) + 1.4, y + 34 + 6.5 * math.sin(a_) + 1.4), fill=k)
        d.ellipse((x + 24, y + 32, x + 28, y + 36), fill=k)
        d.rounded_rectangle((x - 2, y + 6, x + 54, y + 17), radius=6, fill=k)     # sluchátko
        d.rounded_rectangle((x - 2, y + 6, x + 8, y + 24), radius=4, fill=k)
        d.rounded_rectangle((x + 44, y + 6, x + 54, y + 24), radius=4, fill=k)
        d.ctx = None

    def _header(self, d, title, bg=LIGHT, icon=False):
        d.rectangle((0, 0, W, H), fill=bg)
        d.rectangle((0, 0, W, 78), fill=(170, 172, 170))
        if icon:
            self._phone_icon(d, 62, 14)
        f = font(26)
        d.text((400 - f.getlength(title) / 2 + 10, 22), title, font=f, fill=(40, 40, 44))
        self._btn(d, (560, 6, 790, 74), "esc", fill=YELLOW, fg=(170, 80, 10), action=('esc',), icon='door', fsize=24)

    def _phone(self, d):
        self._header(d, "Telefonní seznam", bg=(110, 114, 112), icon=True)
        d.rectangle((14, 92, 700, 430), fill=(112, 116, 114), outline=(70, 70, 70))
        off = self.scroll['phone']
        for i, t in enumerate(PHONES[off:off + 7]):
            d.text((50, 100 + i * 46), t, font=font(30), fill=(250, 250, 250))
        self._btn(d, (710, 92, 790, 330), "", fill=(235, 240, 245), action=None)
        self._btn(d, (710, 340, 790, 430), "", fill=(150, 154, 152), action=('scroll', 'phone', 1))
        self._chev(d, (710, 340, 790, 430), 'd')
        self._btn(d, (710, 92, 790, 150), "", fill=(150, 154, 152), action=('scroll', 'phone', -1))
        self._chev(d, (710, 92, 790, 150), 'u')

    def _manual(self, d):
        self._header(d, "Ruční hlášení")
        off = self.scroll['manual']
        items = MANUAL_MSGS
        rows = items[off * 2: off * 2 + 12]
        for i, t in enumerate(rows):
            r, c = divmod(i, 2)
            rect = (14 + c * 346, 92 + r * 56, 14 + c * 346 + 340, 92 + r * 56 + 52)
            self._btn(d, rect, t, fill=BTN, action=('manual', off * 2 + i), fsize=22)
        d.rectangle((710, 160, 790, 360), fill=(150, 154, 152))                       # dráha posuvníku
        n_ = max(1, (len(items) + 1) // 2 // 6 + (1 if len(items) > 12 else 0))
        th = max(50, 200 // n_)
        ty = 160 + (200 - th) * (off / max(1, n_ - 1))
        d.rectangle((710, ty, 790, ty + th), fill=(150, 196, 236))
        d.line((718, ty + th / 2, 782, ty + th / 2), fill=(120, 160, 205), width=2)
        self._btn(d, (710, 92, 790, 160), "", fill=(235, 235, 235), action=('scroll', 'manual', -1))
        self._chev(d, (710, 92, 790, 160), 'u')
        self._btn(d, (710, 360, 790, 430), "", fill=(235, 235, 235), action=('scroll', 'manual', 1))
        self._chev(d, (710, 360, 790, 430), 'd')

    def _announcer(self, d):
        d.rectangle((60, 40, 740, 420), fill=(95, 99, 97), outline=(60, 60, 60), width=3)
        f = font(30)
        d.text((400 - f.getlength("Nastavení hlásiče") / 2, 62), "Nastavení hlásiče", font=f, fill=(230, 230, 228))
        for i, (nm, lbl) in enumerate([("den", "den"), ("noc", "noc"), ("mic", "mic")]):
            sel = self.announcer_mode == nm
            x0 = 160 + i * 180
            self._btn(d, (x0, 130, x0 + 140, 270), "", fill=GREEN if sel else YELLOW, fg=(30, 90, 30) if sel else (150, 120, 20), action=('ann', nm), fsize=26)
            d.text((x0 + 70, 252), lbl, font=font(26), fill=(30, 90, 30) if sel else (150, 120, 20), anchor='mm')   # text pod ikonou, ne přes ni
            cx, cy = x0 + 70, 180
            k_ = (28, 28, 28)
            d.ctx = 'dim'
            if nm == 'den':
                d.ellipse((cx - 13, cy - 13, cx + 13, cy + 13), outline=k_, width=2.2)
                for a in range(0, 360, 24):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                    d.line((cx + 17 * ca, cy + 17 * sa, cx + 27 * ca, cy + 27 * sa), fill=k_, width=1.8)
            elif nm == 'noc':
                R1, c2x, c2y, R2 = 23, cx + 9, cy - 4, 20                                   # srpek = velký kruh bez menšího
                def _pts(ox, oy, R, inside_of, keep_inside):
                    out = []
                    for n in range(0, 361, 3):
                        px, py = ox + R * math.cos(math.radians(n)), oy + R * math.sin(math.radians(n))
                        ins = (px - inside_of[0]) ** 2 + (py - inside_of[1]) ** 2 < inside_of[2] ** 2
                        out.append((px, py) if ins == keep_inside else None)
                    return out
                o_ = _pts(cx - 4, cy, R1, (c2x, c2y, R2), False)
                i_ = _pts(c2x, c2y, R2, (cx - 4, cy, R1), True)
                def _run(lst):
                    n_ = len(lst)
                    st = next((k for k in range(n_) if lst[k] is None), 0)
                    seq = [lst[(st + k) % n_] for k in range(n_)]
                    return [q for q in seq if q is not None]
                poly = _run(o_) + list(reversed(_run(i_)))
                if len(poly) > 3:
                    d.polygon(poly, fill=(250, 250, 248))
            else:
                d.rounded_rectangle((cx - 7, cy - 28, cx + 7, cy + 2), radius=7, fill=k_)
                d.arc((cx - 14, cy - 12, cx + 14, cy + 14), 0, 180, fill=k_, width=2.4)
                d.line((cx, cy + 14, cx, cy + 22), fill=k_, width=2.4)
                d.line((cx - 9, cy + 23, cx + 9, cy + 23), fill=k_, width=2.4)
        d.ctx = None
        self._esc_btn(d, (80, 300, 260, 380))

    def _skip(self, d):
        self._header(d, "Vynechání zastávek")
        stops = self.info.get('stops', [])
        if not stops:
            d.text((40, 120), "Nejprve zadejte službu (Menu → Služba/Typ JŘ).", font=font(22), fill=(40, 40, 40))
        off = self.scroll.get('skip', 0)
        for i, nm in enumerate(stops[off * 2: off * 2 + 12]):
            r, c = divmod(i, 2)
            idx = off * 2 + i
            skipped = idx in self.skipped
            rect = (14 + c * 346, 92 + r * 56, 14 + c * 346 + 340, 92 + r * 56 + 52)
            self._btn(d, rect, nm[:26], fill=(250, 170, 160) if skipped else BTN, action=('skipstop', idx), fsize=18)
        self._btn(d, (710, 92, 790, 160), "", fill=(235, 235, 235), action=('scroll', 'skip', -1))
        self._chev(d, (710, 92, 790, 160), 'u')
        self._btn(d, (710, 360, 790, 430), "", fill=(235, 235, 235), action=('scroll', 'skip', 1))
        self._chev(d, (710, 360, 790, 430), 'd')

    def _bright(self, d):
        d.rectangle((95, 60, 705, 400), fill=(180, 180, 178), outline=(90, 90, 90), width=3)
        f = font(26)
        d.text((400 - f.getlength("Nastavení jasu") / 2, 72), "Nastavení jasu", font=f, fill=(30, 30, 30))
        d.rectangle((150, 170, 650, 220), fill=(60, 60, 60))
        d.rectangle((150, 170, 150 + 500 * self.brightness, 220), fill=(240, 220, 90))
        self._btn(d, (150, 250, 290, 320), "–", fill=BTN, action=('bright', -0.1), fsize=36)
        self._btn(d, (510, 250, 650, 320), "+", fill=BTN, action=('bright', 0.1), fsize=36)
        self._esc_btn(d, (115, 335, 330, 390))

    # ------------------------------------------------------------------
    # ovládání
    def click(self, x, y):
        if self.slave:
            return False
        if self.ring:
            self.ring = None
            self.dirty = True
            return True
        for rect, act in reversed(self.buttons):
            if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                if act is not None:
                    self.act(act)
                return True
        return False

    def key(self, k):
        """k: '0'..'9', 'back', 'enter', 'esc', 'left', 'right', 'up', 'down'"""
        if self.slave:
            return
        if self.ring:
            self.ring = None
            self.dirty = True
            return
        sc0 = self.screen
        if self.screen == 'params':
            if k.isdigit():
                self.act(('pad', k))
            elif k == 'back':
                self.act(('pad', 'del'))
            elif k == 'enter':
                self.act(('pad', 'ent'))
            elif k in ('left', 'right'):
                self.act(('pad', 'l' if k == 'left' else 'r'))
            elif k in ('up', 'down'):
                self.field_sel = 0 if k == 'up' else 1
                self.cursor = 0
                self.dirty = True
        elif self.screen in ('login', 'service_text'):
            if k.isdigit():
                self.act(('pad', k))
            elif k == 'back':
                self.act(('pad', 'del'))
            elif k == 'enter':
                self.act(('pad', 'ent'))
            elif k in ('left', 'up'):
                self.act(('pad', 'l'))
            elif k in ('right', 'down'):
                self.act(('pad', 'r'))
        elif self.screen == 'timeset':
            if k.isdigit():
                self.act(('pad', k))
            elif k == 'back':
                self.act(('pad', 'del'))
            elif k == 'enter':
                self.act(('pad', 'ent'))
            elif k in ('left', 'right'):
                self.tsel = max(0, min(2, self.tsel + (-1 if k == 'left' else 1)))
                self.dirty = True
        elif self.screen == 'evcset':
            if k.isdigit():
                self.act(('pad', k))
            elif k == 'back':
                self.act(('pad', 'del'))
            elif k == 'enter':
                self.act(('pad', 'ent'))
        elif self.screen == 'alarm':
            if k.isdigit():
                self.act(('pad', k))
            elif k == 'back':
                self.act(('pad', 'del'))
            elif k == 'enter':
                self.act(('pad', 'ent'))
            elif k in ('left', 'right'):
                self.alarm_sel = 0 if k == 'left' else 1
                self.dirty = True
        if k == 'esc':
            self.act(('esc',))
        elif sc0 == 'main' and k == 'enter':
            self.act(('menu',))
        elif sc0 == 'main' and self.skipmode and k in ('left', 'right'):
            self.act(('step', -1 if k == 'left' else 1))
        elif sc0 == 'main' and self.skipmode and k == 'up':
            self.act(('skipoff',))

    def act(self, a):
        self.dirty = True
        k = a[0]
        if k == 'menu':
            self.screen = 'menu'
        elif k == 'esc':
            if self.screen == 'evcset':
                self.screen = 'settings'
            elif self.screen == 'timeset':
                self.screen = 'settings'
            elif self.screen == 'settings':
                self.screen = 'main'
            elif self.screen in ('menu', 'params', 'login', 'alarm', 'phone', 'manual', 'announcer', 'version', 'service_text', 'skip', 'bright'):
                self.screen = 'menu2' if self.screen in ('version', 'service_text', 'announcer', 'skip', 'bright') else 'main'
                if self.screen == 'main' and a is not None:
                    pass
            elif self.screen == 'menu2':
                self.screen = 'menu'
            else:
                self.screen = 'main'
        elif k == 'lfield':
            self.login_sel = a[1]
        elif k == 'sfield':
            self.stext_sel = a[1]
        elif k == 'goto':
            if a[1] == 'params' and not self.logged:
                self.flash("Nejprve se přihlaste: Otevření odpočtu", force=True)
                return
            self.screen = a[1]
            if a[1] == 'params':
                self.field_sel = 0
                self.cursor = 0
                self.fields['sluzba'] = self.service_code if self.service_code != "910" else ""
                self.fields['typ'] = self.typ
            if a[1] == 'service_text':
                self.sf = dict(self.stext_cur)
                self.stext_sel = 0
            if a[1] == 'timeset':
                self.tbuf = (self.info.get('clock', '00:00:00').split(':') + ['00', '00', '00'])[:3]
                self.tsel = 0
            if a[1] == 'alarm':
                self.alarm_buf = [f"{self.alarm[0]:02d}", f"{self.alarm[1]:02d}"] if self.alarm else ["", ""]
                self.alarm_sel = 0
            if a[1] == 'evcset':
                self.evcbuf, self.evc_fresh = self.evc, True
        elif k == 'echo_toggle':
            if self.cb_echo:
                self.cb_echo()
        elif k == 'autologin_toggle':
            if self.cb_autologin:
                self.cb_autologin()
        elif k == 'field':
            self.field_sel = a[1]
            self.cursor = len(self.fields['sluzba' if a[1] == 0 else 'typ'])
        elif k == 'afield':
            self.alarm_sel = a[1]
        elif k == 'tfield':
            self.tsel = a[1]
        elif k == 'pad':
            self._pad(a[1])
        elif k == 'close':
            msg = self.cb_logout() if self.cb_logout else ""
            self.flash(msg or "Odpočet uzavřen")
            self.screen = 'main'
        elif k == 'open':
            if self.logged:
                self.flash("Již přihlášen: " + self.driver_name)
                self.screen = 'main'
            else:
                self.lf = {'evc': '', 'heslo': '', 'kod': ''}
                self.login_sel = 0
                self.screen = 'login'
        elif k == 'step':
            if self.skipmode and self.cb_step:
                self.cb_step(a[1])
        elif k == 'skipmode':
            self.skipmode = True
            self.screen = 'main'
        elif k == 'skipoff':
            self.skipmode = False
        elif k == 'noop':
            pass
        elif k == 'announce':
            if self.cb_announce:
                self.cb_announce(None)
            self.announce_flash = 0.12
        elif k == 'manual':
            i = a[1]
            if self.cb_announce:
                self.cb_announce(MANUAL_TEXTS[i] if i < len(MANUAL_TEXTS) else None)
            self.flash(MANUAL_MSGS[i] if i < len(MANUAL_MSGS) else "")
            self.screen = 'main'
        elif k == 'scroll':
            key, dlt = a[1], a[2]
            lim = {'phone': max(0, len(PHONES) - 7), 'manual': max(0, (len(MANUAL_MSGS) + 1) // 2 // 6 + (1 if len(MANUAL_MSGS) > 12 else 0) - 1),
                   'skip': max(0, (len(self.info.get('stops', [])) // 12))}[key]
            self.scroll[key] = int(np.clip(self.scroll.get(key, 0) + dlt, 0, lim))
        elif k == 'ann':
            self.announcer_mode = a[1]
        elif k == 'night':
            self.night = not self.night
            self.flash("Noční zobrazení " + ("zapnuto" if self.night else "vypnuto"))
        elif k == 'bright':
            self.brightness = float(np.clip(self.brightness + a[1], 0.2, 1.0))
        elif k == 'skipstop':
            nm = a[1]
            if nm in self.skipped:
                self.skipped.discard(nm)
            else:
                self.skipped.add(nm)
            self.flash(("Vynechána: " if nm in self.skipped else "Zrušeno vynechání: ") + self.info.get('stops', [''] * (nm + 1))[nm][:24])
            if self.cb_skip:
                self.cb_skip(self.skipped)

    def _pad(self, c):
        if self.screen == 'evcset':
            if c.isdigit():
                if getattr(self, 'evc_fresh', False):          # první číslice přepíše stávající číslo
                    self.evcbuf, self.evc_fresh = "", False
                if len(self.evcbuf) < 4:
                    self.evcbuf += c
            elif c == 'del':
                self.evcbuf, self.evc_fresh = ("" if getattr(self, 'evc_fresh', False) else self.evcbuf[:-1]), False
            elif c == 'ent':
                if self.evcbuf and self.cb_evc:
                    self.cb_evc(self.evcbuf)
                self.screen = 'settings'
            self.dirty = True
            return
        if self.screen == 'service_text':
            key = ['linka', 'kod'][self.stext_sel]
            if c.isdigit():
                if len(self.sf[key]) < 4:
                    self.sf[key] += c
            elif c == 'del':
                self.sf[key] = self.sf[key][:-1]
            elif c in ('l', 'r'):
                self.stext_sel = 0 if c == 'l' else 1
            elif c == 'ent':
                if self.stext_sel == 0 and (self.sf['linka'] or self.sf['kod']):
                    self.stext_sel = 1
                else:
                    ok, msg = self.cb_stext(self.sf['linka'], self.sf['kod']) if self.cb_stext else (False, "Nedostupné")
                    self.flash(msg, 2.5, force=True)
                    if ok:
                        self.screen = 'menu2'
            return
        if self.screen == 'login':
            key = ['evc', 'heslo', 'kod'][self.login_sel]
            mx = [8, 8, 6][self.login_sel]
            if c.isdigit():
                if len(self.lf[key]) < mx:
                    self.lf[key] += c
            elif c == 'del':
                self.lf[key] = self.lf[key][:-1]
            elif c == 'l':
                self.login_sel = max(0, self.login_sel - 1)
            elif c == 'r':
                self.login_sel = min(2, self.login_sel + 1)
            elif c == 'ent':
                if self.login_sel < 2:
                    self.login_sel += 1
                elif not all(self.lf.values()):
                    self.flash("Vyplňte ev. číslo, heslo i kód řidiče", force=True)
                else:
                    ok, msg, preset = self.cb_login(self.lf['evc'], self.lf['heslo'], self.lf['kod']) if self.cb_login else (False, "Přihlášení není k dispozici", False)
                    if not ok:
                        self.flash(msg, 3.0, force=True)
                    if ok:
                        if preset:
                            self.screen = 'main'
                        else:
                            self.screen = 'params'
                            self.field_sel = 0
                            self.cursor = 0
                            self.fields['sluzba'] = ""
                            self.fields['typ'] = self.typ
                    else:
                        self.lf['heslo'] = ''
                        self.login_sel = 1
        elif self.screen == 'params':
            key = 'sluzba' if self.field_sel == 0 else 'typ'
            maxlen = 3 if self.field_sel == 0 else 1
            txt = self.fields[key]
            if c.isdigit():
                if len(txt) < maxlen:
                    txt = txt[:self.cursor] + c + txt[self.cursor:]
                    self.cursor += 1
                else:
                    txt = txt[:maxlen - 1] + c if maxlen == 1 else txt
                    if maxlen == 3:
                        txt = txt[:self.cursor if self.cursor < 3 else 2] + c + txt[(self.cursor if self.cursor < 3 else 2) + 1:]
                        self.cursor = min(self.cursor + 1, 3)
                self.fields[key] = txt
                if len(txt) == maxlen and self.field_sel == 0 and self.cursor >= 3:
                    self.field_sel = 1
                    self.cursor = 0
            elif c == 'del':
                if self.cursor > 0:
                    txt = txt[:self.cursor - 1] + txt[self.cursor:]
                    self.cursor -= 1
                else:
                    txt = txt[1:]
                self.fields[key] = txt
            elif c == 'l':
                self.cursor = max(0, self.cursor - 1)
            elif c == 'r':
                self.cursor = min(len(txt), self.cursor + 1)
            elif c == 'ent':
                code = self.fields['sluzba'].zfill(3) if self.fields['sluzba'] else ""
                typ = self.fields['typ'] or "1"
                if not code:
                    self.flash("Zadejte číslo služby")
                    return
                ok, msg = (True, "") if self.cb_service is None else self.cb_service(code, typ)
                if ok:
                    self.service_code = code
                    self.typ = typ
                    self.screen = 'main'
                self.flash(msg or ("Služba " + code if ok else "Neplatná služba"))
        elif self.screen == 'timeset':
            i = self.tsel
            if c.isdigit():
                b = self.tbuf[i]
                if len(b) >= 2:
                    b = ""
                b += c
                self.tbuf[i] = b
                if len(b) == 2 and i < 2:
                    self.tsel = i + 1
                    self.tbuf[i + 1] = ""
            elif c == 'del':
                self.tbuf[i] = self.tbuf[i][:-1]
            elif c in ('l', 'r'):
                self.tsel = max(0, min(2, i + (-1 if c == 'l' else 1)))
            elif c == 'ent':
                try:
                    h_, m_, s_ = (int(x or 0) for x in self.tbuf)
                    if 0 <= h_ < 24 and 0 <= m_ < 60 and 0 <= s_ < 60:
                        if self.cb_time:
                            self.cb_time(h_, m_, s_)
                        self.screen = 'main'
                        self.flash(f"Čas {h_:02d}:{m_:02d}:{s_:02d}")
                    else:
                        self.flash("Neplatný čas")
                except ValueError:
                    self.flash("Neplatný čas")
        elif self.screen == 'alarm':
            i = self.alarm_sel
            if c.isdigit():
                b = self.alarm_buf[i]
                if len(b) >= 2:
                    b = ""
                b += c
                self.alarm_buf[i] = b
                if len(b) == 2 and i == 0:
                    self.alarm_sel = 1
                    self.alarm_buf[1] = ""
            elif c == 'del':
                self.alarm_buf[i] = self.alarm_buf[i][:-1]
            elif c in ('l', 'r'):
                self.alarm_sel = 0 if c == 'l' else 1
            elif c == 'ent':
                try:
                    h_ = int(self.alarm_buf[0] or 0); m_ = int(self.alarm_buf[1] or 0)
                    if 0 <= h_ < 24 and 0 <= m_ < 60:
                        self.alarm = (h_, m_)
                        if self.cb_alarm:
                            self.cb_alarm(self.alarm)
                        self.screen = 'main'
                        self.flash(f"Budík {h_:02d}:{m_:02d}")
                    else:
                        self.flash("Neplatný čas")
                except ValueError:
                    self.flash("Neplatný čas")
