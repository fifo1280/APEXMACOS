#!/usr/bin/env python3
"""APEX – simulace palubního počítače DPMLJ (reálná data GTFS, hlášení z mp3, panel na localhostu).

Spuštění:  python app.py            (volitelně:  --port 8017  --gtfs cesta/k/gtfs.zip  --time HH:MM  --warp 10  --no-sound)
"""
import os, sys, time, argparse, threading, webbrowser, datetime as dt

if sys.stdout is None:                      # pythonw / aplikace bez konzole
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")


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


def open_file(path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)
        elif sys.platform == "darwin":
            os.system(f'open "{path}"')
        else:
            os.system(f'xdg-open "{path}" >/dev/null 2>&1 &')
    except Exception as ex:
        print("Soubor nelze otevřít:", ex)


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
    srv, port = server.start(eng, ARGS.port)
    url = f"http://127.0.0.1:{port}/"
    if ARGS.service:
        print("Přihlášení (zkratka --service):", eng.force_login()[:2])
        print("Služba:", eng.set_service(ARGS.service, ARGS.typ or str(eng.typ), force=True))
    print(f"GTFS: {gt.agency} · feed {gt.feed.get('feed_version')} · {gt.first} – {gt.last}")
    print(f"Panel: {url}   (hlášení: {len(ann.items)} souborů, zvuk v aplikaci: {ann.local})")
    from apexsim.users import CONF
    print(f"Hledání spojů a služeb (F7): {url}sluzby")
    print(f"Zastávky na znamení (jen správce, F8): {url}{eng.users.secret}/znameni")
    print(f"Trvalá data (řidiči, heslo, protokol) – přežijí výměnu verze: {CONF}")
    print(f"Správa řidičů (tajná adresa, F6): {url}{eng.users.secret}")
    print("Klávesy: číslice/Enter/Backspace/šipky/Esc = APEX · F2 přehled služeb (PDF) · F3/F4 zdržení −/+30 s · F5 panel · F7 hledání spojů · F11 celá obrazovka")
    pygame.init()
    size = (1280, 720)
    screen = pygame.display.set_mode(size, pygame.RESIZABLE)
    pygame.display.set_caption("APEX")
    surf_big = None          # poslední vykreslený displej (vysoké rozlišení)
    scaled, scaled_for = None, None
    view = (0, 0, 800, 450)  # x, y, w, h displeje v okně
    if not ARGS.no_browser and not ARGS.selftest:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    clock = pygame.time.Clock()
    keymap = {pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter", pygame.K_BACKSPACE: "back", pygame.K_DELETE: "back",
              pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_ESCAPE: "esc"}
    t0 = time.time()
    running = True
    last = time.time()
    shot_done = False
    while running:
        for ev in pygame.event.get():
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
                if ev.mod & pygame.KMOD_META:       # macOS: zkratky s ⌘ (F-klávesy na MacBooku vyžadují fn)
                    k = {pygame.K_p: pygame.K_F5, pygame.K_s: pygame.K_F7, pygame.K_z: pygame.K_F8, pygame.K_a: pygame.K_F6,
                         pygame.K_d: pygame.K_F2, pygame.K_f: pygame.K_F11, pygame.K_LEFTBRACKET: pygame.K_F3,
                         pygame.K_RIGHTBRACKET: pygame.K_F4, pygame.K_q: None}.get(k, k)
                    if k is None:
                        running = False
                        continue
                if k == pygame.K_F2:
                    try:
                        p = make_pdf(gt)
                        eng.apex.flash("Přehled služeb: prehled_sluzeb.pdf", 3.0)
                        open_file(p)
                    except Exception as ex:
                        print("PDF se nepodařilo vytvořit:", ex)
                elif k == pygame.K_F3:
                    eng.add_lag(-30)
                elif k == pygame.K_F4:
                    eng.add_lag(30)
                elif k == pygame.K_F5:
                    webbrowser.open(url)
                elif k == pygame.K_F8:
                    webbrowser.open(url + eng.users.secret + "/znameni")
                elif k == pygame.K_F7:
                    webbrowser.open(url + "sluzby")
                elif k == pygame.K_F6:
                    webbrowser.open(url + eng.users.secret)
                elif k == pygame.K_F11:
                    pygame.display.toggle_fullscreen()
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
            pygame.display.flip()
        clock.tick(20)
        if ARGS.selftest:
            if not shot_done and time.time() - t0 > ARGS.selftest * 0.5:
                os.makedirs("shots", exist_ok=True)
                Image.fromarray(np.asarray(eng.apex.last_img)).save("shots/app_window.png")
                shot_done = True
            if time.time() - t0 > ARGS.selftest:
                running = False
    pygame.quit()


if __name__ == "__main__":
    main()
