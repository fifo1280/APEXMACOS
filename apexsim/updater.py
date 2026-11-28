"""Kontrola a instalace aktualizací z GitHub Releases (soukromý repozitář → potřebuje čtecí token)."""
import os, sys, json, ssl, shutil, tempfile, zipfile, urllib.request
from .users import CONF

REPO = "fifo1280/APEXSIMULACE"
API = os.environ.get("APEX_API", "https://api.github.com")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = {".venv", "installed_version.txt", "token.txt", "shots", "__pycache__", ".git"}


def token():
    t = os.environ.get("APEX_TOKEN", "").strip()
    if t:
        return t
    try:
        with open(os.path.join(CONF, "token.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def save_token(t):
    os.makedirs(CONF, exist_ok=True)
    p = os.path.join(CONF, "token.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(t.strip())
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


def _ctx():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _open(url, timeout=8):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token(), "Accept": "application/vnd.github+json",
                                               "User-Agent": "apex-sim", "X-GitHub-Api-Version": "2022-11-28"})
    return urllib.request.urlopen(req, timeout=timeout, context=_ctx())


def installed():
    try:
        with open(os.path.join(HERE, "installed_version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def _write_installed(tag):
    with open(os.path.join(HERE, "installed_version.txt"), "w", encoding="utf-8") as f:
        f.write(tag)


def latest():
    """Poslední vydání (Release) nebo None."""
    try:
        with _open(f"{API}/repos/{REPO}/releases/latest") as r:
            j = json.loads(r.read().decode("utf-8"))
        return dict(tag=j["tag_name"], name=j.get("name") or j["tag_name"], notes=(j.get("body") or "").strip())
    except Exception:
        return None


def mark_installed():
    """Volá instalátor: zapíše, jakou verzi má uživatel nainstalovanou."""
    l = latest()
    if l:
        _write_installed(l["tag"])
    return l


def check():
    """Vrátí dict nového vydání, pokud je novější než nainstalované; jinak None."""
    if not token():
        return None
    l = latest()
    if not l:
        return None
    cur = installed()
    if not cur:                       # nic nezapsáno (ruční instalace) → jen si zapamatovat, neptat se
        _write_installed(l["tag"])
        return None
    return l if l["tag"] != cur else None


def apply(tag):
    """Stáhne vydání a přepíše soubory programu (ponechá .venv, token a nastavení mimo složku programu)."""
    tmp = tempfile.mkdtemp(prefix="apex-upd-")
    try:
        zp = os.path.join(tmp, "u.zip")
        with _open(f"{API}/repos/{REPO}/zipball/{tag}", timeout=60) as r, open(zp, "wb") as f:
            shutil.copyfileobj(r, f)
        with zipfile.ZipFile(zp) as z:
            z.extractall(os.path.join(tmp, "x"))
        root = None
        for dp, dn, fn in os.walk(os.path.join(tmp, "x")):
            if "app.py" in fn:
                root = dp
                break
        if not root:
            raise RuntimeError("V aktualizaci chybí app.py")
        for name in os.listdir(root):
            if name in KEEP:
                continue
            s, d = os.path.join(root, name), os.path.join(HERE, name)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True)
            else:
                shutil.copy2(s, d)
        _write_installed(tag)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
