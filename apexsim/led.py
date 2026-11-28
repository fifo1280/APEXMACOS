"""Venkovní LED panely: přiřazení (linka, cíl) k hotovým obrázkům (web/led/<styl>/NN.png)."""
import json
import os
import re
import unicodedata

from .server import WEB

_M = None


def _n(s):
    s = re.sub(r"\([^)]*\)", "", s or "")
    s = "".join(c for c in unicodedata.normalize("NFD", s.upper()) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^A-Z0-9]", "", s)
    for a, b in (("KRIZOVATKA", "KRIZ"), ("SIDLISTE", "SIDL"), ("PRUMYSLOVAZONA", "PRUMZONA"), ("ZELEZNICNI", "ZEL"),
                 ("ZELEZNICNIZASTAVKA", "ZELZAST"), ("ZASTAVKA", "ZAST"), ("ZELEZNICNI", "ZEL"), ("ZELZAST", "ZELZAST")):
        s = s.replace(a, b)
    return s


def _load():
    global _M
    if _M is None:
        try:
            with open(os.path.join(WEB, "led", "manifest.json"), encoding="utf8") as f:
                _M = json.load(f)
        except Exception:
            _M = []
        for m in _M:
            extra = "" if m["d2"].lower().startswith(("terminál", "přes", "dále")) else m["d2"]
            m["keys"] = {_n(m["d1"]), _n(m["d1"] + extra)}
    return _M


def match(line, dest):
    """Index obrázku pro linku a cíl, nebo -1 (pak se vykreslí náhradní LED nápis)."""
    try:
        ln = int(str(line).strip())
    except ValueError:
        return -1
    dn = _n(dest)
    best, score = -1, -1
    for m in _load():
        if m["line"] != ln or dn not in m["keys"]:
            continue
        sc = 2 if not m["d2"] else (1 if m["d2"].lower().startswith("terminál") else 0)
        if sc > score:
            best, score = m["i"], sc
    return best
