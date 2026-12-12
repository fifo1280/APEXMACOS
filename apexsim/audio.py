"""Hlášení zastávek z mp3 (data/audio). Typy: CUR = aktuální zastávka, PZ = příští zastávka,
PZK = příští zastávka je konečná, KZ = konečná zastávka."""
import os, json, time, difflib, threading
from .gtfs import norm

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(HERE, "data", "audio")
KIND_TXT = {"CUR": "", "PZ": "Příští zastávka: ", "PZK": "Příští zastávka (konečná): ", "KZ": "Konečná zastávka: "}


class Announcer:
    def __init__(self, local=True):
        self.items = []
        p = os.path.join(AUDIO_DIR, "manifest.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                self.items = json.load(f)
        self.idx = {}
        for it in self.items:
            self.idx.setdefault((it["kind"], it["key"]), []).append(it)
        self.keys = {}
        for (k, key) in self.idx:
            self.keys.setdefault(k, []).append(key)
        self.local = False
        self.echo = False
        self.mixer = None
        self.sounds = {}
        self.playing_until = 0.0
        self.current = None          # dict: kind, name, file, text, t0, dur
        self.seq = 0                 # číslo hlášení – panel podle něj pozná nové
        if local:
            try:
                os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
                import pygame
                if not pygame.mixer.get_init():
                    pygame.mixer.init()
                self.mixer = pygame.mixer
                self.local = True
            except Exception as ex:
                print("Zvuk v aplikaci nedostupný (", ex, ") – hlášení přehraje panel v prohlížeči.")
        self._cache = {}

    def find(self, kind, name, prefer=None):
        key = norm(name)
        if (kind, key) in self.idx:
            return self.idx[(kind, key)][0]
        ck = (kind, key)
        if ck in self._cache:
            return self._cache[ck]
        res = None
        cands = self.keys.get(kind, [])
        m = difflib.get_close_matches(key, cands, n=1, cutoff=0.82)
        if m:
            res = self.idx[(kind, m[0])][0]
        else:
            # začátek názvu (GTFS "Fügnerova" vs "Fügnerova Přestup ...")
            for c in cands:
                if c.startswith(key + " "):
                    res = self.idx[(kind, c)][0]
                    break
        self._cache[ck] = res
        return res

    def announce(self, kind, name):
        """Vrátí popis hlášení (nebo None, když soubor neexistuje) a spustí přehrávání."""
        it = self.find(kind, name)
        if not it:
            for alt in {"PZ": ("PZK", "CUR"), "PZK": ("PZ", "CUR"), "KZ": ("CUR",), "CUR": ()}[kind]:
                it = self.find(alt, name)
                if it:
                    break
        self.seq += 1
        dur = 3.5
        text = KIND_TXT[kind] + name
        if it is None:
            self.current = dict(kind=kind, name=name, file=None, text=text, t0=time.time(), dur=2.5, seq=self.seq)
            return None
        path = os.path.join(AUDIO_DIR, it["file"])
        if self.local:
            try:
                ck = it["file"] + ("|echo" if self.echo else "")
                snd = self.sounds.get(ck)
                if snd is None:
                    snd = self.mixer.Sound(path)
                    if self.echo:
                        snd = self._with_echo(snd)
                    self.sounds[ck] = snd
                dur = snd.get_length()
                self.mixer.stop()
                snd.play()
            except Exception as ex:
                print("Chyba přehrání", path, ex)
        else:
            dur = max(2.0, os.path.getsize(path) / 16000.0)
        self.current = dict(kind=kind, name=name, file=it["file"], text=text, t0=time.time(), dur=dur, seq=self.seq)
        return self.current

    def _with_echo(self, snd):
        """Lehká ozvěna: dvě tlumené kopie se zpožděním (0,17 s a 0,34 s)."""
        try:
            import numpy as np
            a = __import__("pygame").sndarray.array(snd).astype(np.float32)
            freq = self.mixer.get_init()[0]
            out_len = a.shape[0] + int(freq * 0.40)
            shape = (out_len,) + a.shape[1:]
            out = np.zeros(shape, dtype=np.float32)
            out[:a.shape[0]] += a
            for delay, gain in ((0.17, 0.30), (0.34, 0.16)):
                o = int(freq * delay)
                out[o:o + a.shape[0]] += a * gain
            out = np.clip(out, -32768, 32767).astype(np.int16)
            return __import__("pygame").sndarray.make_sound(np.ascontiguousarray(out))
        except Exception as ex:
            print("Ozvěna nelze vytvořit:", ex)
            return snd

    def is_playing(self):
        c = self.current
        return bool(c and time.time() - c["t0"] < c["dur"] + 0.2)

    def beep(self, path_wav=None):
        pass
