"""Logika simulace: služba -> spoje (GTFS) -> poloha vozidla podle jízdního řádu, odchylka, hlášení, budík, stav panelu."""
import time, threading, datetime as dt, math, os, wave, struct, tempfile, random, collections, zlib
from .gtfs import hhmm, DAYNAMES, norm
from .apexui import Apex
from .users import Users, HERE as _HERE, CONF as _CONF

MIN_DWELL = 8.0
DISP_LINE = {"X2": "902", "X3": "903"}                 # jak se linka zobrazuje na panelu a v APEXu
MANIP_LINES = ("X2", "X3")                             # po dojetí náhradní dopravy následuje manipulační jízda do vozovny
TRANSFER = {"X2": "tramvaj", "X3": "tramvaj", "2": "NAD", "3": "NAD"}   # hlášení „Fügnerova Přestup na …“ na konečné


def disp_line(l):
    return DISP_LINE.get(l, l)
LOGFILE = os.path.join(_CONF, "log.csv")
DISPATCH = [
    "Dispečink: Přeji klidnou směnu, na trati je volno.",
    "Dispečink: Na Soukenném náměstí se pohybují cyklisté – opatrně.",
    "Dispečink: Linka 3 hlásí pětiminutové zdržení, přípoj počká.",
    "Dispečink: Kávovar v dílnách je opět funkční. Díky za trpělivost.",
    "Dispečink: Za zastávkou Fügnerova byl nalezen ztracený deštník.",
    "Dispečink: Nezapomeňte zkontrolovat výhybky před konečnou.",
    "Dispečink: V Jablonci prší, počítejte s delší dobou nástupu.",
    "Dispečink: Kontrola jízdenek na lince 11 – cestující mají být připraveni.",
    "Dispečink: Zítra od 5:00 platí upravený jízdní řád v okolí Fügnerovy.",
    "Dispečink: Heslo dne: neuhýbej tramvají!",
    "Dispečink: Prosíme o včasné hlášení zastávek na znamení.",
    "Dispečink: Děkujeme za bezpečnou jízdu – ujeto bez nehody 412 dní.",
]


def hms(sec):
    sec = int(sec) % 86400
    return f"{sec // 3600:02d}:{(sec // 60) % 60:02d}:{sec % 60:02d}"


def make_alarm_wav():
    p = os.path.join(tempfile.gettempdir(), "apexsim_alarm.wav")
    if os.path.exists(p):
        return p
    sr = 22050
    frames = bytearray()
    for rep in range(3):
        for i in range(int(sr * 0.18)):
            frames += struct.pack("<h", int(14000 * math.sin(2 * math.pi * 1500 * i / sr)))
        frames += b"\x00\x00" * int(sr * 0.12)
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(bytes(frames))
    return p


class Engine:
    manip_dest = "Vozovna"
    auto_alarm_key = None
    ring_playing = False
    pz_done = False      # příští zastávka už byla vyhlášena
    ann_off = 0          # o kolik zastávek dál se posunulo další vyhlášení
    def __init__(self, gtfs, announcer, start_time=None, warp=1.0, local_sound=True):
        self.g = gtfs
        self.ann = announcer
        self.lock = threading.RLock()
        now = dt.datetime.now()
        self._real0 = time.time()
        base = now.hour * 3600 + now.minute * 60 + now.second + now.microsecond / 1e6
        self.t_base = base if start_time is None else start_time
        self.warp = warp
        self.today = now.date()
        self.apex = Apex(slave=False, evc="0057")
        self.apex2 = Apex(slave=True, evc="0058")
        self.apex.cb_service = self.set_service
        self.apex.cb_step = self.step
        self.apex.cb_announce = self.manual_announce
        self.apex.cb_alarm = self.set_alarm
        self.apex.cb_time = self.set_time
        self.apex.cb_skip = lambda sk: None
        self.apex.cb_login = self.login
        self.apex.cb_autologin = self.toggle_autologin
        self.apex.cb_evc = self.set_evc
        self._last_login = None
        self.apex.cb_stext = self.set_stext
        self.apex.cb_stext_name = lambda c: __import__('apexsim.stext', fromlist=['x']).resolve(self.g, c)
        self.stext = None                          # dict(line, dest, kod) – služební text
        self.apex.cb_logout = self.logout
        self.users = Users()
        self.apex.auto_on = bool(self.users.get_auto())
        self._echo_path = os.path.join(_CONF, "echo.flag")
        self.ann.echo = self.apex.echo_on = os.path.exists(self._echo_path)
        self.apex.cb_echo = self.toggle_echo
        self.driver = None
        self.session_t0 = None
        self.events = collections.deque(maxlen=300)
        self.msgs = collections.deque(maxlen=20)
        self.next_msg_at = 0.0
        self.stats = {}
        self._reset_stats()
        self.typ = None
        self.date = None
        self.duty_code = None
        self.duty = []
        self.ti = 0
        self.trip = None
        self.stops = []
        self.i = 0
        self.phase = "idle"       # idle / wait / run / end / done
        self.t_arrived = 0.0
        self.t_dep = 0.0
        self.t_arr_next = 0.0
        self.j = 0                # cíl při jízdě
        self.lag = 0.0            # zdržení, které se přičte k nejbližšímu úseku
        self.alarm_fired = None
        self.alarm_until = 0.0
        self.counting = False
        self.panel_seq = 0
        self.cur_announced = False
        self.pz_at = None
        self._set_typ(self._default_typ())
        self.apex.typ = str(self.typ)
        self.alarm_wav = None
        self.sound_alarm = None
        self.sound_click = None
        if self.ann.local:
            try:
                snd = os.path.join(_HERE, "assets", "sounds")
                self.sound_alarm = self.ann.mixer.Sound(os.path.join(snd, "budik.mp3"))
            except Exception:
                pass
        self.refresh_info()

    # ---------------------------------------------------------------- přihlášení, log, statistiky
    def _reset_stats(self):
        self.stats = dict(nastup=0, vystup=0, ve_voze=0, max_ve_voze=0, spoju=0, zastavek=0, hlaseni=0, odchylky=[])

    def log_event(self, kind, detail=""):
        t = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.events.appendleft(dict(t=t, kind=kind, detail=detail, evc=self.apex.evc, driver=(self.driver or {}).get("kod", "")))
        try:
            new = not os.path.exists(LOGFILE)
            with open(LOGFILE, "a", encoding="utf-8") as f:
                if new:
                    f.write("cas;udalost;detail;evc;ridic\n")
                f.write(f"{t};{kind};{detail};{self.apex.evc};{(self.driver or {}).get('kod', '')}\n")
        except Exception:
            pass

    def login(self, evc, heslo, kod):
        """Otevření odpočtu = přihlášení (ev. č. vozu, heslo, kód řidiče)."""
        if not str(evc).strip():
            return False, "Zadejte ev. číslo vozu", False
        with self.lock:
            if heslo is None:                         # zkratka --service (vývoj): bez ověřování
                drv, msg = dict(kod=kod, jmeno="Zkušební řidič"), "Přihlášen"
            else:
                drv, msg = self.users.authenticate(evc.zfill(4), heslo, kod)
            if not drv:
                self.log_event("login-selhal", f"evc {evc}, kód {kod}")
                return False, msg, False
            if heslo is not None:
                self._last_login = (evc.zfill(4), heslo, kod)
            self.driver = drv
            self.apex.evc = evc.zfill(4)
            self.apex.logged = True
            self.apex.driver_name = drv["jmeno"]
            self.session_t0 = time.time()
            self._reset_stats()
            self.counting = True
            self.msgs.clear()
            self.next_msg_at = time.time() + random.uniform(90, 240)
            self.log_event("login", drv["jmeno"])
            preset = False
            if drv.get("sluzba"):
                ok, m = self.set_service(drv["sluzba"], drv.get("typ") or str(self.typ), force=True)
                preset = ok
                if ok:
                    msg += " · " + m
            self.refresh_info()
            return True, msg, preset

    def set_stext(self, linka, kod):
        """Služební text: linka a/nebo kód cíle (zastávky či zvláštního textu). Prázdné obojí = zrušit."""
        from . import stext
        linka, kod = str(linka).strip(), str(kod).strip()
        with self.lock:
            if not linka and not kod:
                self.stext = None
                self.apex.stext_cur = dict(linka="", kod="")
                self.refresh_info()
                return True, "Služební text zrušen"
            dest = ""
            if kod:
                dest = stext.resolve(self.g, kod)
                if not dest:
                    return False, "Neznámý kód " + kod
            if self.duty_code is not None or self.trip is not None:       # služební text ruší službu – nepojede se podle jízdního řádu
                self.counting = False
                self.duty_code, self.duty, self.trip, self.stops = None, [], None, []
                self.phase = "idle"
                self.pz_at = None
                self.apex.service_code = "910"
                self.apex.skipped.clear()
            self.stext = dict(line=linka, dest=dest, kod=kod)
            self.apex.stext_cur = dict(linka=linka, kod=kod)
            self.log_event("sluzebni-text", f"{linka} {dest}".strip())
            self.refresh_info()
            return True, ("Služební text: " + " ".join(x for x in (linka, dest) if x))

    def logout(self):
        with self.lock:
            if self.driver:
                self.log_event("logout", self.driver["jmeno"])
            self.driver = None
            self.stext = None
            self.apex.logged = False
            self.apex.driver_name = ""
            self.counting = False
            self.duty_code, self.duty, self.trip, self.stops = None, [], None, []
            self.phase = "idle"
            self.pz_at = None
            self.apex.service_code = "910"
            self.apex.skipped.clear()
            self.refresh_info()
            return "Odpočet uzavřen"

    def force_login(self):
        return self.login(self.apex.evc, None, "0000")

    def toggle_echo(self):
        with self.lock:
            on = not self.apex.echo_on
            self.apex.echo_on = self.ann.echo = on
            try:
                if on:
                    open(self._echo_path, "w").write("1")
                elif os.path.exists(self._echo_path):
                    os.remove(self._echo_path)
            except Exception:
                pass
            self.apex.flash("Ozvěna hlášení zapnuta" if on else "Ozvěna hlášení vypnuta", force=True)
            self.apex.dirty = True

    def toggle_autologin(self):
        with self.lock:
            if self.apex.auto_on:
                self.users.set_auto(None)
                self.apex.auto_on = False
                self.apex.flash("Automatické přihlášení vypnuto", force=True)
            else:
                if not self._last_login:
                    self.apex.flash("Nejdřív se přihlas heslem, pak zapni automatické přihlášení", force=True)
                    return
                self.users.set_auto(*self._last_login)
                self.apex.auto_on = True
                self.apex.flash("Automatické přihlášení zapnuto", force=True)
            self.apex.dirty = True

    def set_evc(self, val):
        val = (val or "").strip()
        if not val.isdigit() or not (1 <= len(val) <= 4):
            self.apex.flash("Neplatné evidenční číslo")
            return
        val = val.zfill(4)
        self.apex.evc = val
        if self.apex.auto_on and self._last_login:
            _, heslo, kod = self._last_login
            self._last_login = (val, heslo, kod)
            self.users.set_auto(val, heslo, kod)
        self.apex.flash(f"Ev. číslo vozu {val}", force=True)

    def status(self):
        with self.lock:
            st = self.stats
            dv = self.deviation()
            return dict(logged=bool(self.driver), driver=(self.driver or {}).get("jmeno", ""), evc=self.apex.evc, service=self.duty_code, typ=self.typ,
                        line=(self.trip["line"] if self.trip else ""), phase=self.phase, deviation=None if dv is None else int(dv),
                        trip=f"{self.ti + 1}/{len(self.duty)}" if self.duty else "", nastup=st["nastup"], ve_voze=st["ve_voze"],
                        events=list(self.events)[:40], msgs=list(self.msgs)[:8], auto=self.apex.auto)

    # ---------------------------------------------------------------- čas
    def now(self):
        return (self.t_base + (time.time() - self._real0) * self.warp) % 86400

    def set_time(self, h, m, sec=0):
        """Přetočí čas simulace na přesný čas (dnešní datum zůstává); aktivní služba se znovu zařadí podle nového času."""
        with self.lock:
            target = h * 3600 + m * 60 + sec
            self.t_base = target - (time.time() - self._real0) * self.warp
            self.alarm_fired = None if hasattr(self, "alarm_fired") else None
            code, typ = self.duty_code, self.typ
            if code and self.duty and not self.stext:
                self.set_service(code, typ, force=True)
            self.log_event("cas", f"čas přetočen na {h:02d}:{m:02d}:{sec:02d}")
            self.refresh_info()

    def _default_typ(self):
        from .gtfs import day_type
        return day_type(self.today)

    def _set_typ(self, typ):
        self.typ = typ
        self.date = self.g.pick_date(typ, self.today)
        self.duties = self.g.duties(self.date)

    # ---------------------------------------------------------------- služba
    def set_service(self, code, typ, force=False):
        with self.lock:
            if not self.driver and not force:
                return False, "Nejprve se přihlaste (Menu → Otevření odpočtu)"
            try:
                typ = int(typ)
            except ValueError:
                return False, "Neplatný typ JŘ"
            if typ not in (1, 2, 3):
                return False, "Typ JŘ: 1 pracovní den, 2 sobota, 3 neděle/svátek"
            code = code.strip().zfill(3)
            if typ != self.typ:
                self._set_typ(typ)
            duty = self.duties.get(code)
            if not duty:
                return False, f"Služba {code} neexistuje"
            self.duty_code, self.duty = code, duty
            self.apex.service_code, self.apex.typ = code, str(typ)
            t = self.now()
            # po zadání služby se začíná na první zastávce nejbližšího spoje, který ještě nevyjel
            # (odchylka = aktuální čas − jízdním řádem daný odjezd, tedy např. −3:30)
            k = None
            for n, tr in enumerate(duty):
                if tr["stops"][0]["dep"] >= t:
                    k = n
                    break
            if k is None:                               # všechny spoje už vyjely – poslední rozjetý
                k = len(duty) - 1
                for n, tr in enumerate(duty):
                    if tr["end"] + 60 > t:
                        k = n
                        break
            self._load_trip(k, t)
            self.stext = None
            self.apex.stext_cur = dict(linka="", kod="")
            self.log_event("sluzba", f"{code}/{duty[0]['line']} typ {typ}")
            self.refresh_info()
            self.apex.screen = "main"
            return True, f"Služba {code}, linka {duty[0]['line']}"

    def _dcase(self, name):
        """Reálný APEX zobrazuje cíl nekonzistentně – u některých linek/dnů velkými písmeny, jinde normálně."""
        return name.upper() if getattr(self, "_dest_upper", True) else name

    def _load_trip(self, k, t):
        self.ti = k
        self.trip = self.duty[k]
        self.stops = self.trip["stops"]
        seed = f"{self.duty_code}-{self.trip.get('id', '')}"
        self._dest_upper = (zlib.crc32(seed.encode("utf-8")) % 2) == 0
        self.lag = 0.0
        self.apex.skipped.clear()
        self.cur_announced = False
        self.pz_done = False
        self.ann_off = 0
        self.pz_at = None
        self.dev_arr = None
        st = self.stops
        if t <= st[0]["dep"]:
            self._enter_wait(0, t, quiet=True)
            return
        # vozidlo je už na trati – umístit podle jízdního řádu
        for n in range(len(st) - 1):
            if t < st[n]["dep"]:
                break
            if t < st[n + 1]["arr"]:
                self.i, self.j, self.phase = n, n + 1, "run"
                self.t_dep = st[n]["dep"]
                self.t_arr_next = st[n + 1]["arr"]
                return
            if t < st[n + 1]["dep"]:
                self._enter_wait(n + 1, st[n + 1]["arr"], quiet=True)
                return
        if t >= st[-1]["arr"]:
            self._enter_end(st[-1]["arr"], quiet=True)

    def _enter_wait(self, i, t, quiet=False):
        self.i = i
        self.phase = "wait"
        self.t_arrived = t
        self.pz_done = False
        self.ann_off = 0
        if not quiet:
            self._announce_here()

    def _enter_end(self, t, quiet=False):
        self.end_sw = None
        self.i = len(self.stops) - 1
        self.phase = "end"
        self.t_arrived = t
        if not quiet:
            self._announce_here()

    def _next_idx(self, i):
        j = i + 1
        while j < len(self.stops) - 1 and j in self.apex.skipped:
            j += 1
        return j

    def _prev_idx(self, i):
        j = i - 1
        while j > 0 and j in self.apex.skipped:
            j -= 1
        return max(j, 0)

    # ---------------------------------------------------------------- hlášení
    def _final_name(self, nm):
        """Na konečné Fügnerova u linek 2, 3 (výluka) a X2, X3 se hlásí „Přestup na NAD / tramvaj“."""
        from .gtfs import norm as _n
        if self.trip and _n(nm) == "fugnerova" and self.trip["line"] in TRANSFER:
            return "Fügnerova Přestup na " + TRANSFER[self.trip["line"]]
        return nm

    def _announce_here(self):
        if not self.stops:
            return
        nm = self.stops[self.i]["name"]
        if self.i == len(self.stops) - 1:
            self.ann.announce("KZ", self._final_name(nm))
        else:
            self.ann.announce("CUR", nm)
        self.apex.announce_flash = 0.12
        self.stats["hlaseni"] += 1

    def _enter_manip(self, dest="Vozovna"):
        """Manipulační jízda. APEX: cíl MANIPULAČNÍ JÍZDA, příští zastávka = dest; panel: cíl = dest."""
        self.stops = [dict(name=dest, arr=0, dep=0, zone="1")]
        self.manip_dest = dest
        self.i, self.j = 0, 0
        t = self.now()
        nxt = self.duty[self.ti + 1]["stops"][0]["dep"] if self.ti + 1 < len(self.duty) else None
        self.manip_next = nxt                                    # odchylka a Odjezd se po celou manipulační jízdu vztahují k odjezdu dalšího spoje
        self.phase = "manip"
        self.cur_announced = False
        self.pz_at = None
        self.log_event("manipulacni-jizda", dest)

    def _manip_arrived(self):
        """Dojezd manipulační jízdy: z Fügnerovy do Vozovny → zpět na Fügnerovu → další spoj."""
        t = self.now()
        if self.manip_dest == "Vozovna" and self.ti + 1 < len(self.duty):
            self._enter_manip("Fügnerova")
        elif self.manip_dest == "Fügnerova" and self.ti + 1 < len(self.duty):
            self._load_trip(self.ti + 1, t)
        else:
            self.phase = "done"

    def display_idx(self):
        """Zastávka, kterou ukazuje displej jako 'příští' a panel dole."""
        if not self.stops or self.phase in ("idle", "done", "end", "manip"):
            return None
        last = len(self.stops) - 1
        if self.phase == "run":
            return min(self.j + self.ann_off, last)
        # po zahlášení aktuální zastávky se displej, panel i odchylka přepnou na další zastávku
        if self.cur_announced:
            return min(self._next_idx(self.i) + self.ann_off, last)
        return self.i

    def _announce_next(self):
        j = self._next_idx(self.i) if self.phase == "wait" else self.j
        j = min(j + self.ann_off, len(self.stops) - 1)
        self.pz_done = True
        nm = self.stops[j]["name"]
        if j == len(self.stops) - 1:
            self.ann.announce("PZK", self._final_name(nm))
        else:
            self.ann.announce("PZ", nm)
        self.apex.announce_flash = 0.12
        self.stats["hlaseni"] += 1

    def manual_announce(self, text):
        """Vyhlaš (text=None) = hlášení podle stavu; text = ruční hlášení (jen doplňková funkce)."""
        with self.lock:
            if text:
                self.ann.current = dict(kind="MAN", name=text, file=None, text=text, t0=time.time(), dur=3.0, seq=self.ann.seq + 1)
                self.ann.seq += 1
                return
            if self.phase == "manip":                      # 1. stisk: příští zastávka Vozovna, 2. stisk: Vozovna (příjezd)
                if not self.cur_announced:
                    self.ann.announce("PZ", self.manip_dest)
                    self.cur_announced = True
                else:
                    self.ann.announce("CUR", self.manip_dest)
                    self._manip_arrived()
                return
            if not self.stops or self.phase in ("idle", "done"):
                return
            if self.apex.auto:
                # automatika: stisk = aktuální zastávka (za 10 s se sama vyhlásí příští);
                # stisk po vyhlášení příští = jako příjezd na ni → vyhlásí se tato zastávka jako aktuální
                if self.phase == "end":
                    self._announce_here()
                    self.cur_announced = True
                    c = self.ann.current or {}
                    self.end_sw = time.time() + float(c.get("dur", 3.0)) + 3.0      # po vyhlášení konečné se linka sama přepne na další spoj
                    return
                if self.phase == "run":
                    if self.pz_done:
                        self._force_arrive()
                    else:
                        self._announce_next()
                    self.pz_at = None
                    return
                if not self.cur_announced:
                    self._announce_here()
                    self.cur_announced = True
                    c = self.ann.current or {}
                    self.pz_at = time.time() + float(c.get("dur", 3.0)) + 10.0
                elif not self.pz_done:
                    self.pz_at = None
                    self._announce_next()
                else:
                    self.pz_at = None
                    self._force_arrive()
                return
            # ruční režim: 1. stisk aktuální, 2. stisk odjezd + příští, 3. příjezd + aktuální …
            if self.phase == "wait" and not self.cur_announced:
                self._announce_here()
                self.cur_announced = True
            elif self.phase == "wait":
                self._depart(self.now())
                self._announce_next()
            elif self.phase == "run":
                self._arrive(self.now())
                self._announce_here()
                self.cur_announced = True
            elif self.phase == "end":
                if not self.cur_announced:
                    self._announce_here()
                    self.cur_announced = True
                else:
                    self._next_trip(self.now())

    def _force_arrive(self):
        """Vozidlo se přesune na příští zastávku a hlásí ji jako aktuální (CUR, u konečné KZ)."""
        t = self.now()
        if self.phase == "wait":
            self._depart(t)
        self._arrive(t)
        self._announce_here()
        self.cur_announced = True
        if self.phase == "wait":
            c = self.ann.current or {}
            self.pz_at = time.time() + float(c.get("dur", 3.0)) + 10.0

    def play_click(self):
        """Zvuk kliknutí je vypnutý."""
        return
        """"""
        try:
            if self.sound_click:
                self.sound_click.play()
        except Exception:
            pass

    def _ring(self, info):
        self.apex.ring = info
        self.apex.ring_t = 0.0
        self.apex.dirty = True
        if self.sound_alarm:
            try:
                self.sound_alarm.play(loops=-1)
                self.ring_playing = True
            except Exception:
                pass

    def _stop_ring_sound(self):
        self.ring_playing = False
        try:
            if self.sound_alarm:
                self.sound_alarm.stop()
        except Exception:
            pass

    def set_alarm(self, al):
        self.alarm_fired = None

    def _odpocet(self, open_):
        self.counting = open_
        return "Odpočet otevřen" if open_ else "Odpočet uzavřen"

    # ---------------------------------------------------------------- krokování / auto
    def step(self, d):
        with self.lock:
            if d == 0 or not self.stops or self.phase == "manip":
                return
            if d > 0:
                self._advance_manual()
            else:
                if self.phase == "run":
                    self.phase = "wait"
                elif self.phase in ("wait", "end") and self.i > 0:
                    self.i = self._prev_idx(self.i)
                    self.phase = "wait"

    def _advance_manual(self):
        t = self.now()
        if self.phase == "wait":
            self._depart(t)
        elif self.phase == "run":
            self._arrive(t)
        elif self.phase == "end":
            self._next_trip(t)

    def _depart(self, t):
        j = self._next_idx(self.i)
        self.j = j
        st = self.stops
        sched_run = max(30.0, st[j]["arr"] - st[self.i]["dep"])
        recover = min(max(t - st[self.i]["dep"], 0.0), 15.0, sched_run * 0.2)
        noise = max(-15.0, min(15.0, random.gauss(0, 6.0)))          # přirozené kolísání jízdy (provoz, nástup cestujících)
        run = max(20.0, sched_run - recover + self.lag + noise)
        self.lag = 0.0
        self.t_dep = t
        self.t_arr_next = t + run
        self.phase = "run"
        self.cur_announced = False
        self.pz_done = False
        self.ann_off = 0
        self.pz_at = None

    def _arrive(self, t):
        dv = self.deviation()
        self.dev_arr = dv
        self.i = self.j
        self.cur_announced = False
        self.extra_dwell = random.choice([0, 0, 0, 0, 3, 6, 10, 16])
        self._pax()
        if dv is not None:
            self.stats["odchylky"].append(dv)
        self.log_event("prijezd", self.stops[self.i]["name"])
        if self.i == len(self.stops) - 1:
            self._enter_end(t, quiet=True)
        else:
            self._enter_wait(self.i, t, quiet=True)

    def _pax(self):
        st = self.stats
        out = min(st["ve_voze"], random.randint(0, max(1, st["ve_voze"] // 2 + 2)))
        inn = random.randint(0, 9) if self.i != len(self.stops) - 1 else 0
        if self.i == len(self.stops) - 1:
            out = st["ve_voze"]
        st["ve_voze"] += inn - out
        st["nastup"] += inn
        st["vystup"] += out
        st["zastavek"] += 1
        st["max_ve_voze"] = max(st["max_ve_voze"], st["ve_voze"])

    def _manip_after_trip(self):
        """Náhradní doprava X2/X3: po dojetí na Fügnerovu (nebo po posledním spoji) následuje manipulační jízda do vozovny."""
        if not self.trip or self.trip["line"] not in MANIP_LINES:
            return False
        return norm(self.trip["stops"][-1]["name"]) == "fugnerova" or self.ti + 1 >= len(self.duty)

    def _next_trip(self, t):
        self.stats["spoju"] += 1
        if self._manip_after_trip():
            self._enter_manip("Vozovna")
        elif self.ti + 1 < len(self.duty):
            self._load_trip(self.ti + 1, t)
        else:
            self.phase = "done"

    def add_lag(self, s):
        with self.lock:
            self.lag += s
            if self.phase == "run":
                self.t_arr_next += s

    def tick(self, dt_):
        with self.lock:
            t = self.now()
            self.apex.tick(dt_)
            if self.pz_at and time.time() >= self.pz_at:
                self.pz_at = None
                if self.stops and self.phase == "wait":
                    self._announce_next()
            if self.apex.auto and self.stops:
                if self.phase == "wait":
                    due = max(self.stops[self.i]["dep"], self.t_arrived + MIN_DWELL + getattr(self, "extra_dwell", 0))
                    if t >= due and not (self.i == 0 and False):
                        self._depart(t)
                elif self.phase == "run":
                    if t >= self.t_arr_next:
                        self._arrive(t)
                elif self.phase == "end":
                    if getattr(self, "end_sw", None) and time.time() >= self.end_sw:
                        self.end_sw = None
                        self._next_trip(t)
                    elif t >= self.t_arrived + 45:
                        if self._manip_after_trip():
                            self._next_trip(t)
                        elif self.ti + 1 < len(self.duty) and t >= self.duty[self.ti + 1]["dep"] - 600:
                            self._next_trip(t)
            # budík: vlastní (jen „Budík“) a automatický minutu před odjezdem z první zastávky spoje
            al = self.apex.alarm
            if al:
                cur = (int(t) // 3600 % 24, int(t) // 60 % 60)
                key = (al, self.date, cur)
                if cur == tuple(al) and self.alarm_fired != key:
                    self.alarm_fired = key
                    self._ring(dict(title="Budík", lines=[]))
            if self.stops and self.phase == "wait" and self.i == 0 and self.trip:
                st0 = self.stops[0]
                key = (self.duty_code, self.ti)
                if self.auto_alarm_key != key and st0["dep"] - 60 <= t < st0["dep"] + 120:
                    self.auto_alarm_key = key
                    self._ring(dict(title="Odjezd ze zastávky", lines=[]))
            if self.ring_playing and not self.apex.ring:
                self._stop_ring_sound()
            self.refresh_info()

    # ---------------------------------------------------------------- odvozené údaje
    def deviation(self):
        if not self.stops or self.phase in ("idle", "done"):
            return None
        t = self.now()
        if self.phase == "manip":                    # čas do odjezdu dalšího spoje: − = ještě je čas (napřed), + = zpoždění
            nx = getattr(self, "manip_next", None)
            return None if nx is None else t - nx
        st = self.stops
        if self.phase == "end":
            if self.ti + 1 < len(self.duty) and not self._manip_after_trip():
                return t - self.duty[self.ti + 1]["dep"]      # do odjezdu dalšího spoje − , po něm +
            return t - st[self.i]["arr"]
        if self.phase == "wait":
            # na zastávce se odchylka počítá vždy k jízdnímu řádem danému odjezdu (nic neskáče při hlášení)
            dd = t - st[self.i]["dep"]
            da = getattr(self, "dev_arr", None)
            if da is not None:                       # plynule z odchylky při příjezdu k odchylce vůči odjezdu (bez skoku při stání)
                dd = max(dd, da - (t - self.t_arrived))
            return dd
        i, j = self.i, self.j
        # odchylka za jízdy počítá vždy k jízdním řádem danému příjezdu na příští zastávku – reálný čas jen
        # plyne dopředu, takže záporná hodnota jen odpočítává k 0 a nikdy dál neroste (žádný skok/couvání)
        return t - st[j]["arr"]

    def _is_req(self, name, tsec):
        """Zastávka na znamení (značka „x“ v jízdním řádu DPMLJ). Konečná zastávka na znamení nikdy není."""
        return self.users.is_req(name)

    def bottom_idx(self):
        """Řádek dole na panelu: při stání aktuální zastávka, při jízdě příští – koncová zastávka jen nahoře."""
        if not self.stops or self.phase in ("idle", "done", "end", "manip"):
            return None
        k = self.display_idx()
        return None if k is None or k >= len(self.stops) - 1 else k

    def refresh_info(self):
        info = self.apex.info
        t = self.now()
        info["clock"] = hms(t)
        d = self.today
        info["date"] = d.strftime("%d. %m. %Y").replace(" 0", " ").lstrip("0")
        info["tt_source"] = self.g.feed.get("feed_version", "")
        if self.phase == "manip":
            info.update(target="MANIPULAČNÍ JÍZDA", next_stop=self.manip_dest, dep=hhmm(self.manip_next) if getattr(self, "manip_next", None) is not None else "", dev=self.deviation(), stops=[self.manip_dest], active=True,
                        line_txt=f"{self.duty_code}/{disp_line(self.trip['line'])}", service_text="Manipulační jízda")
        elif self.stops and self.phase not in ("idle", "done"):
            st = self.stops
            k = self.display_idx()
            if k is None:
                k = self.i
            info["target"] = self._dcase(st[-1]["name"])
            info["next_stop"] = st[k]["name"]
            if self.phase == "end":
                info["dep"] = hhmm(st[self.i]["arr"])
            else:                                            # stejný čas jako u téže zastávky na panelu
                info["dep"] = hhmm(st[k]["dep"] if k == 0 else st[k]["arr"])
            info["line_txt"] = f"{self.duty_code}/{disp_line(self.trip['line'])}"
            info["dev"] = self.deviation()
            info["stops"] = [s["name"] for s in st]
            info["service_text"] = f"Služba {self.duty_code} · linka {self.trip['line']} · {DAYNAMES[self.typ]}"
            info["active"] = True
        else:
            info.update(target="", next_stop="", dep="00:00", line_txt="910/910", dev=None, stops=[], active=False)
            if self.phase == "done":
                info["target"] = "KONEC SLUŽBY"
        if self.stext and self.stext.get("dest"):
            info["target"] = self.stext["dest"].upper()
        info["driver"] = (self.driver or {}).get("jmeno", "")
        info["pax"] = self.stats["ve_voze"]
        info["trip_txt"] = (f"Spoj {self.ti + 1}/{len(self.duty)}  ·  {self.stops[0]['name']} → {self.stops[-1]['name']}" if self.stops else "")
        info["stats"] = dict(self.stats, odchylky=list(self.stats["odchylky"]))
        info["msgs"] = list(self.msgs)
        info["since"] = dt.datetime.fromtimestamp(self.session_t0).strftime("%H:%M") if self.session_t0 else ""
        key = repr(sorted((k, repr(round(v) if isinstance(v, float) else v)) for k, v in info.items()))   # desetinná odchylka nesmí překreslovat každý snímek
        if key != getattr(self, "_infokey", None):
            self._infokey = key
            self.apex.dirty = True
        i2 = self.apex2.info
        i2["clock"], i2["date"] = info["clock"], info["date"]

    def panel_state(self):
        """Data pro HTML panel (linka 17 – vzhled z prezentace)."""
        with self.lock:
            t = self.now()
            now = dt.datetime.now()
            out = dict(clock=f"{int(t) // 3600 % 24:02d}:{int(t) // 60 % 60:02d}", sec=int(t) % 60, real=time.time(),
                       phase=self.phase, line=(disp_line(self.trip["line"]) if self.trip else ""), bottom=None, upcoming=[], dest=None,
                       hidden=False, logged=bool(self.driver), duty=self.duty_code, date=self.date.isoformat() if self.date else "",
                       local_audio=self.ann.local)
            if self.phase == "manip":
                out["dest"] = dict(name=self.manip_dest.upper())
                out["line"] = "903"                               # 903 = Manipulační jízda (viz stext.SPECIAL)
            elif not self.stops or self.phase in ("idle", "done"):
                out["dest"] = dict(name="MANIPULAČNÍ JÍZDA")      # nic zadáno / odpočet neotevřen
                out["line"] = "903"
            if self.stops and self.phase not in ("idle", "done", "manip"):
                st = self.stops
                last = len(st) - 1
                out["dest"] = dict(name=self._dcase(st[last]["name"]))
                b = self.bottom_idx()

                def row(k):
                    s = st[k]
                    tm = s["dep"] if k == 0 else s["arr"]
                    return dict(name=s["name"], time=hhmm(tm), zone=s["zone"], idx=k, req=self._is_req(s["name"], tm))
                if b is not None:
                    out["bottom"] = row(b)
                    rest = []
                    k = b + 1
                    while k < last:
                        if k not in self.apex.skipped:
                            rest.append(k)
                        k += 1
                    out["upcoming"] = [row(k) for k in rest[:3]]
                    out["hidden"] = len(rest) > 3
                    out["upcoming_ext"] = [row(k) for k in rest[:7]]    # pro venkovní panel (víc zastávek v řadě)
                    out["hidden_ext"] = len(rest) > 7
                out["bottom_is_current"] = self.phase == "wait" and not self.cur_announced
            if self.stext:                                    # služební text přepíše linku a/nebo cíl na panelu
                if self.stext.get("line"):
                    out["line"] = self.stext["line"]
                elif self.stext.get("kod"):
                    out["line"] = self.stext["kod"]               # bez linky – ukáže se zadaný kód (např. 910, 903…)
                if self.stext.get("dest"):
                    out.update(dest=dict(name=self.stext["dest"].upper()), bottom=None, upcoming=[], hidden=False,
                               upcoming_ext=[], hidden_ext=False)
            out.setdefault("upcoming_ext", [])
            out.setdefault("hidden_ext", False)
            c = self.ann.current
            if c:
                out["ann"] = dict(seq=c["seq"], file=c["file"], text=c["text"], kind=c["kind"], name=c["name"], dur=c["dur"])
                out["announcing"] = self.ann.is_playing()
            else:
                out["announcing"] = False
            return out
