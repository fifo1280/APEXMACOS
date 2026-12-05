"""Správa vozů, řidičů (kód + heslo) a zastávek na znamení – ukládá se do data/users.json a data/znameni.json."""
import os, sys, re, json, threading, hashlib, hmac, secrets, time, urllib.request
from .gtfs import norm

HERE = sys._MEIPASS if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def conf_dir():
    """Trvalá složka mimo program (přežije výměnu verzí): %APPDATA%\\apex-sim, ~/.apex-sim nebo $APEX_SIM_HOME."""
    d = os.environ.get("APEX_SIM_HOME")
    if not d:
        if sys.platform == "darwin":                       # macOS: ~/Library/Application Support/apex-sim
            d = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "apex-sim")
        else:
            base = os.environ.get("APPDATA") if os.name == "nt" and os.environ.get("APPDATA") else os.path.expanduser("~")
            d = os.path.join(base, "apex-sim" if os.name == "nt" else ".apex-sim")
    try:
        os.makedirs(d, exist_ok=True)
        return d
    except Exception:
        return os.path.join(HERE, "data")


CONF = conf_dir()


def _persist(name):
    """Soubor v trvalé složce; při první spuštění se přenese ze staré složky data/ (starší verze)."""
    dst = os.path.join(CONF, name)
    old = os.path.join(HERE, "data", name)
    if not os.path.exists(dst) and os.path.exists(old) and os.path.abspath(old) != os.path.abspath(dst):
        try:
            import shutil
            shutil.copy2(old, dst)
        except Exception:
            pass
    return dst


USERS = _persist("users.json")
REQ = _persist("znameni.json")
AUTO = _persist("auto_login.json")

DEFAULT = {
    "vehicles": [
        {"evc": "0057", "typ": "T3R.SLF", "depo": "Liberec – Vratislavice", "poznamka": "hlavní vůz"},
        {"evc": "0058", "typ": "T3R.SLF", "depo": "Liberec – Vratislavice", "poznamka": "podřízený (zadní) vůz"},
        {"evc": "0071", "typ": "T3R.SLF", "depo": "Liberec – Vratislavice", "poznamka": ""},
    ],
    "drivers": [],
}
DEFAULT_REQ = []   # skutečný seznam je v data/znameni_dpmlj.json (z jízdních řádů DPMLJ), dál se upravuje na /znameni


def canon(name):
    """Srovnávací tvar názvu zastávky: „Stráž n. Nis. X“ (jízdní řády) = „Stráž nad Nisou X“ (GTFS) = „Vratislavice n.N. …“."""
    return re.sub(r"\bnad nisou\b|\bn nis\b|\bn n\b|\bnn\b", "nn", norm(name))


ITER = 200_000
ADMIN = dict(salt="f3198d2ee1686276e07d52e5c820fe91", hash="c49c43799190976174651e3f204cacc00349fa364c781df96383c13fde4ec931")     # heslo správce (jen hash, čisté heslo není nikde uloženo)


def _hash(pw, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt_hex), ITER).hex()


def _mk(pw):
    salt = secrets.token_hex(16)
    return salt, _hash(pw, salt)


def _secure(path):
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


class Users:
    def __init__(self):
        self.lock = threading.RLock()
        self.secret = self._secret()
        self.data = self._load(USERS, DEFAULT)
        self.tokens = {}                  # relace správce (jen v paměti)
        self.fails = []                   # časy neúspěšných pokusů o přihlášení správce
        self.data.pop("admin", None)       # starší verze ukládala heslo správce zde; nově je pevně dané
        migrated = False
        for d in self.data.get("drivers", []):          # staré čisté heslo → hash se solí
            if "heslo" in d:
                d["salt"], d["hash"] = _mk(str(d.pop("heslo")))
                migrated = True
        if migrated:
            self.save()
        r = self._load(REQ, {"stops": DEFAULT_REQ})
        self.req = set(r.get("stops", []))
        self.seeded = bool(r.get("seeded"))
        if not self.seeded:                                   # jednorázově přidat seznam z jízdních řádů DPMLJ (data/znameni_dpmlj.json)
            try:
                with open(os.path.join(HERE, "data", "znameni_dpmlj.json"), encoding="utf-8") as fh:
                    d = json.load(fh)
                self.req |= set(d.get("stops", []))
                self.seeded = True
                self.save_req()
            except Exception:
                pass
        self.remote = self._load(os.path.join(CONF, "remote_cache.json"), {"drivers": []}).get("drivers", [])
        self.remote_ok = None                              # None = zatím nezkoušeno, True/False = poslední stažení
        self.remote_at = 0.0
        threading.Thread(target=self.refresh_remote, daemon=True).start()
        if not os.path.exists(USERS):
            self.save()
        if not os.path.exists(REQ):
            self.save_req()

    @staticmethod
    def _secret():
        """Náhodná tajná adresa správy; uložená v data/admin_path.txt (nikde se nezveřejňuje, jen se vypíše do konzole)."""
        f = _persist("admin_path.txt")
        try:
            v = open(f, encoding="utf-8").read().strip()
            if len(v) >= 12:
                return v
        except Exception:
            pass
        import secrets
        v = "s-" + secrets.token_urlsafe(18)
        try:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(v)
            _secure(f)
        except Exception:
            pass
        return v

    @staticmethod
    def _load(path, default):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return json.loads(json.dumps(default))

    def save(self):
        with self.lock:
            with open(USERS, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            _secure(USERS)

    def save_req(self):
        with self.lock:
            with open(REQ, "w", encoding="utf-8") as f:
                json.dump({"seeded": self.seeded, "stops": sorted(self.req)}, f, ensure_ascii=False, indent=2)

    def get_auto(self):
        """Uložené přihlašovací údaje pro automatické přihlášení při startu (jen na tomto počítači)."""
        d = self._load(AUTO, {})
        return d if d.get("on") and d.get("evc") and d.get("kod") else None

    def set_auto(self, evc=None, heslo=None, kod=None):
        with self.lock:
            if evc is None:
                try:
                    os.remove(AUTO)
                except Exception:
                    pass
                return
            with open(AUTO, "w", encoding="utf-8") as f:
                json.dump({"on": True, "evc": evc, "heslo": heslo, "kod": kod}, f, ensure_ascii=False)
            _secure(AUTO)

    # --- sdílený seznam řidičů (stahuje se z adresy, kterou nastavíte jednou; nové řidiče pak přidáváte bez nového balíčku)
    def remote_url(self):
        for p in (os.path.join(CONF, "remote_url.txt"), os.path.join(HERE, "data", "remote_url.txt")):
            try:
                with open(p, encoding="utf-8") as f:
                    u = f.read().strip()
                if u.startswith("http"):
                    return u
            except Exception:
                pass
        return ""

    def refresh_remote(self, timeout=5):
        url = self.remote_url()
        if not url:
            return False
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "apex-sim", "Cache-Control": "no-cache"})
            import ssl
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                data = json.loads(r.read().decode("utf-8"))
            L = [dict(kod=str(d["kod"]), jmeno=str(d.get("jmeno", "")), salt=str(d["salt"]), hash=str(d["hash"])) for d in data.get("drivers", [])]
            with self.lock:
                self.remote = L
                self.remote_ok, self.remote_at = True, time.time()
            with open(os.path.join(CONF, "remote_cache.json"), "w", encoding="utf-8") as f:
                json.dump({"drivers": L}, f, ensure_ascii=False)
            _secure(os.path.join(CONF, "remote_cache.json"))
            return True
        except Exception:
            self.remote_ok, self.remote_at = False, time.time()
            return False

    def export_shared(self):
        with self.lock:
            return dict(drivers=[dict(kod=d["kod"], jmeno=d["jmeno"], salt=d["salt"], hash=d["hash"]) for d in self.data["drivers"]])

    def remote_info(self):
        return dict(url=self.remote_url(), ok=self.remote_ok, count=len(self.remote))

    def set_remote_url(self, url):
        url = url.strip()
        if url and not url.startswith("http"):
            return False, "Adresa musí začínat http(s)://"
        with open(os.path.join(CONF, "remote_url.txt"), "w", encoding="utf-8") as f:
            f.write(url)
        if not url:
            self.remote = []
            return True, "Sdílený seznam vypnut"
        ok = self.refresh_remote()
        return True, ("Načteno řidičů: %d" % len(self.remote)) if ok else "Adresa uložena, ale seznam se nepodařilo stáhnout"

    # --- ověření
    def _find(self, kod):
        d = next((d for d in self.data["drivers"] if d["kod"] == kod), None)
        return d or next((d for d in self.remote if d["kod"] == kod), None)

    def authenticate(self, evc, heslo, kod):
        with self.lock:
            drv = self._find(kod)
            ok = bool(drv) and hmac.compare_digest(_hash(heslo, drv["salt"]), drv["hash"])
            if not ok and self.remote_url() and time.time() - self.remote_at > 3:   # nový řidič mohl být právě přidán – stáhnout znovu
                if self.refresh_remote(4):
                    drv = self._find(kod)
                    ok = bool(drv) and hmac.compare_digest(_hash(heslo, drv["salt"]), drv["hash"])
            if not ok:
                time.sleep(0.6)                                  # zpomalení hádání hesla
                return None, "Chybný kód řidiče nebo heslo"
            return dict(kod=drv["kod"], jmeno=drv["jmeno"]), "Přihlášen: " + drv["jmeno"]

    # --- správa
    def set_driver(self, d):
        kod = str(d.get("kod", "")).strip()
        heslo = str(d.get("heslo", "")).strip()
        if not (kod.isdigit() and 1 <= len(kod) <= 6):
            return False, "Kód řidiče: 1–6 číslic"
        with self.lock:
            L = self.data["drivers"]
            old = next((x for x in L if x["kod"] == kod), None)
            if heslo:
                if not (heslo.isdigit() and 1 <= len(heslo) <= 8):
                    return False, "Heslo: 1–8 číslic"
                salt, h = _mk(heslo)
            elif old:                                           # prázdné heslo při úpravě = beze změny
                salt, h = old["salt"], old["hash"]
            else:
                return False, "Zadej heslo (1–8 číslic)"
            rec = dict(kod=kod, jmeno=str(d.get("jmeno", "")).strip() or ("Řidič " + kod), salt=salt, hash=h)
            if old:
                L[L.index(old)] = rec
            else:
                L.append(rec)
            self.save()
        return True, "Uloženo"

    def public_drivers(self):
        with self.lock:
            return [dict(kod=d["kod"], jmeno=d["jmeno"]) for d in self.data["drivers"]]

    # --- správce (heslo správce se při prvním přihlášení nastaví; ukládá se jen jako hash)
    def admin_state(self):
        return "set"

    def admin_login(self, heslo):
        now = time.time()
        with self.lock:
            self.fails = [t for t in self.fails if now - t < 300]
            if len(self.fails) >= 5:
                return None, "Příliš mnoho pokusů, zkus to za chvíli"
            if not hmac.compare_digest(_hash(heslo, ADMIN["salt"]), ADMIN["hash"]):
                self.fails.append(now)
                time.sleep(0.8)
                return None, "Chybné heslo"
            tok = secrets.token_urlsafe(24)
            self.tokens[tok] = now + 3600
            return tok, "OK"

    def admin_ok(self, tok):
        with self.lock:
            exp = self.tokens.get(tok or "")
            return bool(exp and exp > time.time())

    def del_driver(self, kod):
        with self.lock:
            self.data["drivers"] = [x for x in self.data["drivers"] if x["kod"] != kod]
            self.save()
        return True, "Smazáno"

    def set_vehicle(self, v):
        evc = str(v.get("evc", "")).strip()
        if not (evc.isdigit() and 1 <= len(evc) <= 4):
            return False, "Ev. číslo vozu: 1–4 číslice"
        evc = evc.zfill(4)
        rec = dict(evc=evc, typ=str(v.get("typ", "")).strip() or "T3R.SLF", depo=str(v.get("depo", "")).strip(), poznamka=str(v.get("poznamka", "")).strip())
        with self.lock:
            L = self.data["vehicles"]
            for i, x in enumerate(L):
                if x["evc"] == evc:
                    L[i] = rec
                    break
            else:
                L.append(rec)
            self.save()
        return True, "Uloženo"

    def del_vehicle(self, evc):
        with self.lock:
            self.data["vehicles"] = [x for x in self.data["vehicles"] if x["evc"] != evc]
            self.save()
        return True, "Smazáno"

    def is_req(self, name):
        c = canon(name)
        return any(canon(x) == c for x in self.req)

    def set_req(self, name, on):
        with self.lock:
            c = canon(name)
            self.req = {x for x in self.req if canon(x) != c}
            if on:
                self.req.add(name)
            self.save_req()
        return True, "Uloženo"