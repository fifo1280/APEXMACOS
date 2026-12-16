#!/usr/bin/env python3
"""APEX – simulace palubního počítače DPMLJ (reálná data GTFS, hlášení z mp3, panel na localhostu).

Spuštění:  python app.py            (volitelně:  --port 8017  --gtfs cesta/k/gtfs.zip  --time HH:MM  --warp 10  --no-sound)
"""
import os, sys, time, argparse, threading, webbrowser, datetime as dt

if sys.stdout is None:                      # pythonw / aplikace bez konzole
    sys.stdout = sys.stderr = open(os.devnull, "w")

for _st in (sys.stdout, sys.stderr):          # konzole cp1250 neumí všechny znaky (−, ▲ …)
    try:
        _st.reconfigure(errors="replace")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

ap = argparse.ArgumentParser(description="APEX – simulace palubního počítače")
ap.add_argument("--gtfs", default=None, help="složka nebo zip s GTFS (výchozí data/gtfs, případně nejnovější *.zip v data/)")
ap.add_argument("--port", type=int, default=8017, help="port panelu na localhostu")
ap.add_argument("--time", default=None, help="začít v jiný čas HH:MM (výchozí: skutečný čas)")
ap.add_argument("--warp", type=float, default=1.0, help="zrychlení času (testování)")
ap.add_argument("--no-sound", action="store_true", help="hlášení nepřehrávat v aplikaci (přehraje je panel v prohlížeči)")
ap.add_argument("--no-browser", action="store_true", help="neotvírat panel automaticky")
ap.add_argument("--service", default=None, help="předvyplnit službu, např. 034")
ap.add_argument("--typ", default=None, help="typ JŘ 1/2/3 (s --service)")
ap.add_argument("--selftest", type=float, default=0, help="test: běžet N sekund a skončit (bez okna)")
ARGS = ap.parse_args()

if ARGS.selftest:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np
from PIL import Image
import pygame

from apexsim.gtfs import Gtfs, DAYNAMES, hhmm
from apexsim.audio import Announcer
from apexsim.engine import Engine
from apexsim import server

def find_gtfs():
    if ARGS.gtfs:
        return ARGS.gtfs
    d = os.path.join(HERE, "data")
    zips = sorted([os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".zip")], key=os.path.getmtime)
    return zips[-1] if zips else os.path.join(d, "gtfs")


DBG = []


def dbg(msg):
    """Záznam pro ladicí okno (F1) a soubor debug.log."""
    line = time.strftime("%H:%M:%S ") + str(msg)
    DBG.append(line)
    del DBG[:-200]
    print("DBG", line)
    try:
        from apexsim.users import CONF
        with open(os.path.join(CONF, "debug.log"), "a", encoding="utf8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def open_file(path):
    """Otevře soubor; když systém nepomůže, zkusí prohlížeč. Vrací True/False."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)
            return True
        if sys.platform == "darwin":
            return os.system(f'open "{path}"') == 0
        if os.system(f'xdg-open "{path}" >/dev/null 2>&1') == 0:
            return True
    except Exception as ex:
        dbg(f"open_file: systém selhal: {ex!r}")
    try:
        import webbrowser, pathlib
        return bool(webbrowser.open(pathlib.Path(path).resolve().as_uri()))
    except Exception as ex:
        dbg(f"open_file: prohlížeč selhal: {ex!r}")
        return False


def make_pdf(gt):
    from tools.make_pdf import build
    from apexsim.users import CONF
    out = os.path.join(CONF, "prehled_sluzeb.pdf")
    build(gt, out)
    return out


def main():
    gt = Gtfs(find_gtfs())
    ann = Announcer(local=not ARGS.no_sound)
    st = None
    if ARGS.time:
        h, m = ARGS.time.split(":")
        st = int(h) * 3600 + int(m) * 60
    eng = Engine(gt, ann, start_time=st, warp=ARGS.warp)
    import collections
    eng.remote_q = collections.deque()               # příkazy z telefonu/tabletu (zpracuje tato smyčka)
    srv, port = server.start(eng, ARGS.port)
    lan = f"http://{server.lan_ip()}:{port}/"
    url = f"http://127.0.0.1:{port}/"
    if ARGS.service:
        print("Přihlášení (zkratka --service):", eng.force_login()[:2])
        print("Služba:", eng.set_service(ARGS.service, ARGS.typ or str(eng.typ), force=True))
        eng.apex.screen = 'main'
    else:
        auto = eng.users.get_auto()
        if auto:
            ok, msg, preset = eng.login(auto.get('evc', ''), auto.get('heslo', ''), auto.get('kod', ''))
            print("Automatické přihlášení:", msg)
            eng.apex.screen = 'main' if ok else 'login'
        else:
            eng.apex.screen = 'login'
    print(f"GTFS: {gt.agency} · feed {gt.feed.get('feed_version')} · {gt.first} – {gt.last}")
    print(f"Panel: {url}   (hlášení: {len(ann.items)} souborů, zvuk v aplikaci: {ann.local})")
    from apexsim.users import CONF
    print(f"Ovládání z telefonu/tabletu (F9, QR kódy): {lan}telefon")
    print(f"Hledání spojů a služeb (F4): {url}sluzby")
    print(f"Zastávky na znamení (jen správce, F8): {url}{eng.users.secret}/znameni")
    print(f"Trvalá data (řidiči, heslo, protokol) – přežijí výměnu verze: {CONF}")
    print(f"Správa řidičů (tajná adresa, F7): {url}{eng.users.secret}")
    print("Klávesy: číslice/Enter/Backspace/šipky/Esc = APEX · F1 nápověda (přehled kláves) · F2 panel · F3 nastavení simulace (čas, automatické přihlášení, ev. číslo)"
          " · F4 hledání spojů · F5 přehled služeb (PDF) · F6 kódy služebních textů (PDF) · F7 správa řidičů · F8 zastávky na znamení · F9 QR kódy (ovládání z telefonu/tabletu) · F10 ladění · F11 celá obrazovka")
    pygame.init()
    size = (1280, 720)
    screen = pygame.display.set_mode(size, pygame.RESIZABLE)
    pygame.display.set_caption("APEX")
    try:                                                   # ikona okna: skříň APEXu
        pygame.display.set_icon(pygame.image.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")))
    except Exception:
        pass
    surf_big = None          # poslední vykreslený displej (vysoké rozlišení)
    scaled, scaled_for = None, None
    view = (0, 0, 800, 450)  # x, y, w, h displeje v okně
    if not ARGS.no_browser and not ARGS.selftest:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    from apexsim import updater
    upd = dict(info=None, state="none", msg="")           # none | ask | busy | error
    if not ARGS.selftest and not os.environ.get("APEX_NO_UPDATE") and not getattr(sys, "frozen", False):
        def _chk():
            try:
                i = updater.check()
                if i:
                    upd.update(info=i, state="ask")
            except Exception:
                pass
        threading.Thread(target=_chk, daemon=True).start()
    restart = False
    uf = {}

    def upd_font(sz, bold=False):
        k = (sz, bold)
        if k not in uf:
            from apexsim.fonts import font as _f
            uf[k] = pygame.font.Font(os.path.join(HERE, "assets", "fonts", "LiberationSans-%s.ttf" % ("Bold" if bold else "Regular")), sz)
        return uf[k]

    def upd_rects(sw, sh):
        w, h = min(sw - 30, 560), 210
        bx, by = (sw - w) // 2, (sh - h) // 2
        return (bx, by, w, h), (bx + w - 330, by + h - 62, 150, 44), (bx + w - 165, by + h - 62, 135, 44)

    def upd_draw(scr):
        sw, sh = scr.get_size()
        box, b1, b2 = upd_rects(sw, sh)
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA); shade.fill((0, 0, 0, 150)); scr.blit(shade, (0, 0))
        pygame.draw.rect(scr, (38, 40, 43), box, border_radius=14)
        pygame.draw.rect(scr, (255, 153, 0), (box[0], box[1], box[2], 5), border_top_left_radius=14, border_top_right_radius=14)
        i = upd["info"]
        scr.blit(upd_font(24, True).render("Je dostupná nová verze", True, (255, 255, 255)), (box[0] + 28, box[1] + 26))
        if upd["state"] == "ask":
            scr.blit(upd_font(17).render(f"{i['name']}  (nainstalováno: {updater.installed() or '?'})", True, (190, 195, 200)), (box[0] + 28, box[1] + 66))
            scr.blit(upd_font(17).render("Chcete aktualizovat? Program se po aktualizaci restartuje.", True, (232, 232, 232)), (box[0] + 28, box[1] + 94))
            for r, t, fill, fg in ((b1, "Později", (70, 74, 79), (232, 232, 232)), (b2, "Aktualizovat", (255, 153, 0), (23, 24, 26))):
                pygame.draw.rect(scr, fill, r, border_radius=10)
                tt = upd_font(18, True).render(t, True, fg); scr.blit(tt, tt.get_rect(center=(r[0] + r[2] // 2, r[1] + r[3] // 2)))
        elif upd["state"] == "busy":
            scr.blit(upd_font(18).render("Aktualizuji… prosím čekejte.", True, (232, 232, 232)), (box[0] + 28, box[1] + 90))
        else:
            scr.blit(upd_font(16).render("Aktualizace selhala: " + upd["msg"][:60], True, (255, 107, 107)), (box[0] + 28, box[1] + 90))
            r = b2; pygame.draw.rect(scr, (70, 74, 79), r, border_radius=10)
            tt = upd_font(18, True).render("Zavřít", True, (232, 232, 232)); scr.blit(tt, tt.get_rect(center=(r[0] + r[2] // 2, r[1] + r[3] // 2)))

    qr_on = [False]
    qr_cache = {}

    qr_state = {"err": None, "busy": False}

    def qr_matrix(u):
        if u not in qr_cache:
            try:
                import segno
            except ImportError:
                if not qr_state["busy"] and not qr_state["err"]:
                    qr_state["busy"] = True

                    def _inst():
                        try:
                            import subprocess, importlib
                            r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "segno"],
                                               capture_output=True, text=True, timeout=300)
                            importlib.invalidate_caches()
                            import segno  # noqa
                        except Exception as ex:
                            qr_state["err"] = f"chybí knihovna segno (pip install segno): {ex}"
                        qr_state["busy"] = False
                    threading.Thread(target=_inst, daemon=True).start()
                return None
            qr_cache[u] = [list(r) for r in segno.make(u, error="m", micro=False).matrix]
        return qr_cache[u]

    def qr_draw(scr):
        try:
            _qr_draw(scr)
        except Exception as ex:
            qr_on[0] = False
            dbg(f"QR: CHYBA {type(ex).__name__}: {ex}")

    def _qr_draw(scr):
        sw, sh = scr.get_size()
        if scaled is not None:
            scr.fill((0, 0, 0)); scr.blit(scaled, view[:2])
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA); shade.fill((0, 0, 0, 215)); scr.blit(shade, (0, 0))
        items = [("APEX", "ovládání a displej", lan + "apex"), ("PANELY", "vnitřní panel 1 a 2", lan + "telefon")]
        ft = upd_font(max(14, min(26, sh // 26))); fs_ = upd_font(max(11, min(17, sh // 40)))
        side = min(sw // 2 - 40, sh - 190)
        title = ft.render("Naskenuj mobilem nebo tabletem (stejná Wi-Fi jako tento počítač)  ·  F9 / Esc zavře", True, (255, 200, 80))
        scr.blit(title, ((sw - title.get_width()) // 2, 14))
        mats = [qr_matrix(u) for _, _, u in items]
        if not all(mats):
            msg = qr_state["err"] or ("Instaluji knihovnu segno…" if qr_state["busy"] else "Čekám…")
            t = ft.render(msg, True, (255, 120, 120) if qr_state["err"] else (255, 200, 80)); scr.blit(t, ((sw - t.get_width()) // 2, sh // 2 - 30))
            for k_, (_, _, u) in enumerate(items):
                t = fs_.render(u, True, (120, 200, 255)); scr.blit(t, ((sw - t.get_width()) // 2, sh // 2 + 10 + k_ * 24))
            pygame.display.flip()
            return
        cell = max(2, side // (max(len(m_) for m_ in mats) + 4))
        for i_, (nm, sub, u) in enumerate(items):
            m = qr_matrix(u); n = len(m) + 4
            qs = cell * n
            cx = sw // 4 + i_ * (sw // 2)
            x0, y0 = cx - qs // 2, 60 + ft.get_height() + 6
            pygame.draw.rect(scr, (255, 255, 255), (x0, y0, qs, qs))
            for r_, row in enumerate(m):
                for c_, v_ in enumerate(row):
                    if v_:
                        pygame.draw.rect(scr, (0, 0, 0), (x0 + (c_ + 2) * cell, y0 + (r_ + 2) * cell, cell, cell))
            t1 = ft.render(nm, True, (255, 255, 255)); scr.blit(t1, (cx - t1.get_width() // 2, y0 - t1.get_height() - 4))
            t2 = fs_.render(sub, True, (190, 200, 210)); scr.blit(t2, (cx - t2.get_width() // 2, y0 + qs + 8))
            t3 = fs_.render(u, True, (120, 200, 255)); scr.blit(t3, (cx - t3.get_width() // 2, y0 + qs + 10 + t2.get_height()))
        pygame.display.flip()

    HELP = [
        ("F1", "tato nápověda", "Cmd+I"), ("F2", "výběr panelů v prohlížeči", "Cmd+P"), ("F3", "nastavení simulace (čas, automatické přihlášení, ev. č.)", "Cmd+T"),
        ("F4", "hledání spojů a služeb", "Cmd+S"), ("F5", "přehled služeb (PDF)", "Cmd+D"), ("F6", "kódy služebních textů (PDF)", "Cmd+X"),
        ("F7", "správa řidičů", "Cmd+A"), ("F8", "zastávky na znamení", "Cmd+Z"), ("F9", "QR kódy – ovládání z telefonu/tabletu", "Cmd+R"),
        ("F10", "ladění (diagnostika)", "Cmd+B"), ("F11", "celá obrazovka", "Cmd+F"),
    ]

    def help_draw(scr):
        sw, sh = scr.get_size()
        if scaled is not None:
            scr.fill((0, 0, 0)); scr.blit(scaled, view[:2])
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA); shade.fill((12, 13, 15, 232)); scr.blit(shade, (0, 0))
        fz = max(15, min(28, sh // 26))
        ft, fb, fs_ = upd_font(fz + 6), upd_font(fz), upd_font(max(11, fz - 6))
        w = min(sw - 40, 900); x0 = (sw - w) // 2; y = max(16, (sh - (len(HELP) * (fz + 16) + 130)) // 2)
        t = ft.render("Nápověda – klávesy", True, (255, 153, 0)); scr.blit(t, (x0, y)); y += t.get_height() + 6
        pygame.draw.rect(scr, (255, 153, 0), (x0, y, w, 3)); y += 16
        for k_, txt, mac in HELP:
            r = pygame.Rect(x0, y, 78 if fz > 18 else 64, fz + 8)
            pygame.draw.rect(scr, (58, 61, 66), r, border_radius=7)
            kk = fb.render(k_, True, (255, 255, 255)); scr.blit(kk, (r.centerx - kk.get_width() // 2, r.y + 3))
            scr.blit(fb.render(txt, True, (232, 234, 237)), (r.right + 16, r.y + 3))
            m = fs_.render("Mac: " + mac, True, (150, 158, 168)); scr.blit(m, (x0 + w - m.get_width(), r.y + 6))
            y += fz + 16
        y += 6
        for ln in ("APEX: číslice, Enter, Backspace, šipky, Esc  ·  myš = dotyk", "F1 / Esc / klik zavře nápovědu  ·  na MacBooku jsou F-klávesy s fn nebo Cmd zkratkami"):
            t = fs_.render(ln, True, (150, 158, 168)); scr.blit(t, (x0, y)); y += t.get_height() + 4
        pygame.display.flip()

    def dbg_draw(scr):
        sw, sh = scr.get_size()
        if scaled is not None:
            scr.fill((0, 0, 0)); scr.blit(scaled, view[:2])
        shade = pygame.Surface((sw, sh), pygame.SRCALPHA); shade.fill((0, 0, 0, 225)); scr.blit(shade, (0, 0))
        fs = max(11, min(16, sh // 32))
        ft = upd_font(fs)
        try:
            import reportlab
            rl = "reportlab " + reportlab.Version
        except Exception as ex:
            rl = "reportlab CHYBÍ (" + type(ex).__name__ + ") → pip install reportlab"
        try:
            from apexsim.users import CONF as _C
            w_ = os.access(_C, os.W_OK)
        except Exception:
            _C, w_ = "?", False
        head = [f"LADĚNÍ (F10 zavře)  ·  python {sys.version.split()[0]}  ·  {sys.platform}  ·  pygame {pygame.version.ver}",
                f"{rl}  ·  {sys.executable}",
                f"data: {_C}  (zápis {'OK' if w_ else 'NELZE'})",
                f"fps {clock.get_fps():.0f}  ·  okno {sw}×{sh}  ·  aktualizace: {upd['state']}  ·  fáze: {getattr(eng, 'phase', '?')}",
                "-" * 60]
        y = 8
        for i_, t in enumerate(head):
            scr.blit(ft.render(t, True, (255, 200, 80) if i_ == 0 else (200, 220, 255)), (10, y)); y += fs + 3
        rows = int((sh - y - 8) / (fs + 3))
        for t in DBG[-rows:]:
            col = (255, 110, 110) if ("CHYBA" in t or "SELHALO" in t or "PROČ" in t or "selhal" in t) else (225, 225, 225)
            scr.blit(ft.render(t[:int(sw / (fs * 0.52))], True, col), (10, y)); y += fs + 3
        pygame.display.flip()

    def upd_go():
        def _w():
            try:
                updater.apply(upd["info"]["tag"])
                upd["state"] = "restart"
            except Exception as ex:
                upd.update(state="error", msg=str(ex))
        upd["state"] = "busy"
        threading.Thread(target=_w, daemon=True).start()

    clock = pygame.time.Clock()
    dbg_on = [False]
    help_on = [False]
    full = [False]
    win_size = [(1280, 720)]
    dbg(f'start: python {sys.version.split()[0]}, {sys.platform}, pygame {pygame.version.ver}')
    keymap = {pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter", pygame.K_BACKSPACE: "back", pygame.K_DELETE: "back",
              pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_ESCAPE: "esc"}
    t0 = time.time()
    running = True
    last = time.time()
    shot_done = False
    while running:
        while eng.remote_q:
            try:
                c = eng.remote_q.popleft()
                if c[0] == "click":
                    eng.apex.click(c[1], c[2])
                else:
                    eng.apex.key(c[1])
                eng.play_click()
            except Exception as ex:
                dbg(f"vzdálené ovládání: {ex!r}")
        for ev in pygame.event.get():
            if help_on[0] and ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                if ev.type == pygame.MOUSEBUTTONDOWN or ev.key in (pygame.K_F1, pygame.K_ESCAPE, pygame.K_RETURN) or (ev.mod & pygame.KMOD_META and ev.key == pygame.K_i):
                    help_on[0] = False; scaled = None
                continue
            if qr_on[0] and ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                if ev.type == pygame.MOUSEBUTTONDOWN or ev.key in (pygame.K_F9, pygame.K_ESCAPE, pygame.K_RETURN) or (ev.mod & pygame.KMOD_META and ev.key == pygame.K_r):
                    qr_on[0] = False; scaled = None
                continue
            if upd["state"] in ("ask", "error") and ev.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
                _, b1, b2 = upd_rects(*screen.get_size())
                inr = lambda r: ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and r[0] <= ev.pos[0] < r[0] + r[2] and r[1] <= ev.pos[1] < r[1] + r[3]
                if upd["state"] == "ask":
                    if inr(b2) or (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER)):
                        upd_go()
                    elif inr(b1) or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                        upd["state"] = "none"; scaled = None
                else:
                    if inr(b2) or (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_ESCAPE)):
                        upd["state"] = "none"; scaled = None
                continue
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == getattr(pygame, 'WINDOWEXPOSED', -1):
                scaled = None
            elif ev.type == pygame.VIDEORESIZE:
                size = (max(320, ev.w), max(180, ev.h))
                screen = pygame.display.set_mode(size, pygame.RESIZABLE)
                scaled = None
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                vx, vy, vw, vh = view
                if vw > 0 and vx <= ev.pos[0] < vx + vw and vy <= ev.pos[1] < vy + vh:
                    eng.apex.click((ev.pos[0] - vx) * 800 / vw, (ev.pos[1] - vy) * 450 / vh)
                    eng.play_click()
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                dbg(f"klávesa {pygame.key.name(k)} (kód {k}, mod {ev.mod})")
                if ev.mod & pygame.KMOD_META:       # macOS: zkratky s ⌘ (F-klávesy na MacBooku vyžadují fn)
                    k = {pygame.K_p: pygame.K_F2, pygame.K_t: pygame.K_F3, pygame.K_s: pygame.K_F4, pygame.K_d: pygame.K_F5,
                         pygame.K_x: pygame.K_F6, pygame.K_a: pygame.K_F7, pygame.K_z: pygame.K_F8, pygame.K_r: pygame.K_F9, pygame.K_i: pygame.K_F1, pygame.K_b: pygame.K_F10,
                         pygame.K_f: pygame.K_F11, pygame.K_q: None}.get(k, k)
                if k == pygame.K_F1:
                    help_on[0] = not help_on[0]; dbg_on[0] = False
                    scaled = None
                    continue
                if k == pygame.K_F10:
                    dbg_on[0] = not dbg_on[0]; help_on[0] = False
                    scaled = None
                    continue
                    if k is None:
                        running = False
                        continue
                if k in (pygame.K_F5, pygame.K_F6):
                    def _pdf(kind=k):
                        dbg("PDF: start " + ("F5 přehled služeb" if kind == pygame.K_F5 else "F6 služební texty"))

                        def _build():
                            if kind == pygame.K_F5:
                                return make_pdf(gt)
                            from tools.make_pdf import build_stext
                            from apexsim.users import CONF as _C
                            return build_stext(gt, os.path.join(_C, "sluzebni_texty.pdf"))
                        try:
                            try:
                                p = _build()
                            except ImportError as ex:
                                dbg(f"PDF: chybí modul '{getattr(ex, 'name', ex)}' v tomto Pythonu: {sys.executable}")
                                dbg("PDF: instaluji reportlab přímo do tohoto Pythonu (chvíli to trvá)…")
                                import subprocess, importlib
                                r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "reportlab"],
                                                   capture_output=True, text=True, timeout=300)
                                for ln in ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-4:]:
                                    dbg("pip: " + ln[:110])
                                importlib.invalidate_caches()
                                p = _build()
                            dbg(f"PDF: vytvořeno {p} ({os.path.getsize(p)} B)")
                            ok = open_file(p)
                            dbg(f"PDF: otevření {'OK' if ok else 'SELHALO'}")
                        except Exception as ex:
                            import traceback; traceback.print_exc()
                            dbg(f"PDF: CHYBA {type(ex).__name__}: {ex}")
                    threading.Thread(target=_pdf, daemon=True).start()
                elif k == pygame.K_F2:
                    webbrowser.open(url + "panely")
                elif k == pygame.K_F3:
                    eng.apex.act(('goto', 'settings'))
                elif k == pygame.K_F4:
                    webbrowser.open(url + "sluzby")
                elif k == pygame.K_F7:
                    webbrowser.open(url + eng.users.secret)
                elif k == pygame.K_F8:
                    webbrowser.open(url + eng.users.secret + "/znameni")
                elif k == pygame.K_F9:
                    qr_on[0] = True
                elif k == pygame.K_F11:
                    try:
                        if not full[0]:
                            win_size[0] = screen.get_size()
                            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                        else:
                            screen = pygame.display.set_mode(win_size[0], pygame.RESIZABLE)
                        full[0] = not full[0]
                        dbg(f"celá obrazovka: {'zapnuta' if full[0] else 'vypnuta'} ({screen.get_size()})")
                    except Exception as ex:
                        dbg(f"F11 selhalo: {ex!r}")
                    scaled = None
                else:
                    name = keymap.get(k)
                    if name:
                        eng.apex.key(name)
                        eng.play_click()
                    elif ev.unicode and ev.unicode.isdigit():
                        eng.apex.key(ev.unicode)
                        eng.play_click()
        now = time.time()
        eng.tick(now - last)
        last = now
        if eng.apex.dirty or surf_big is None:
            rgb = np.ascontiguousarray(eng.apex.render())
            surf_big = pygame.image.frombuffer(rgb.tobytes(), (rgb.shape[1], rgb.shape[0]), "RGB")
            scaled = None
        sw, sh = screen.get_size()
        if scaled is None or scaled_for != (sw, sh):
            f = min(sw / 800, sh / 450)
            vw, vh = max(1, int(800 * f)), max(1, int(450 * f))
            view = ((sw - vw) // 2, (sh - vh) // 2, vw, vh)
            scaled = pygame.transform.smoothscale(surf_big, (vw, vh))
            scaled_for = (sw, sh)
            screen.fill((0, 0, 0))
            screen.blit(scaled, view[:2])
            if not (qr_on[0] or help_on[0] or dbg_on[0]):     # s překryvem se překresluje a přepíná jen jednou za snímek (bez blikání)
                pygame.display.flip()
        if upd["state"] in ("ask", "busy", "error"):
            upd_draw(screen)
            pygame.display.flip()
        if qr_on[0]:
            qr_draw(screen)
        if help_on[0]:
            help_draw(screen)
        if dbg_on[0]:
            dbg_draw(screen)
        if upd["state"] == "restart":
            restart = True; running = False
        clock.tick(60)
        if ARGS.selftest:
            if not shot_done and time.time() - t0 > ARGS.selftest * 0.5:
                os.makedirs("shots", exist_ok=True)
                Image.fromarray(np.asarray(eng.apex.last_img)).save("shots/app_window.png")
                shot_done = True
            if time.time() - t0 > ARGS.selftest:
                running = False
    pygame.quit()
    if restart:                                        # po aktualizaci spustit program znovu
        time.sleep(0.5)
        os.execv(sys.executable, [sys.executable] + sys.argv)


if __name__ == "__main__":
    main()
