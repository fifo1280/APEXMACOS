#!/usr/bin/env python3
"""Připraví hlášení: rozbalené mp3 (i s názvy '#U00fa' z chybného rozbalení zipu) -> data/audio + manifest.json.

Použití: python tools/prepare_audio.py SLOZKA_S_MP3 [--out data/audio]
Název souboru = typ hlášení + název zastávky:
  'Jméno.mp3'      aktuální zastávka (bez předpony)
  'PZ Jméno.mp3'   příští zastávka
  'PZK Jméno.mp3'  příští zastávka je konečná
  'KZ Jméno.mp3'   konečná zastávka
"""
import os, re, sys, json, shutil, unicodedata, argparse


def dec(n):
    return unicodedata.normalize("NFC", re.sub(r'#U([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), n))


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r'[^a-z0-9]+', ' ', s)
    return " ".join(s.split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "audio"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    items = []
    used = set()
    for fn in sorted(os.listdir(a.src)):
        if not fn.lower().endswith(".mp3"):
            continue
        base = dec(fn)[:-4].strip()
        m = re.match(r'^(PZK|PZ|KZ)\s+(.*)$', base, re.I)
        kind, name = (m.group(1).upper(), m.group(2).strip()) if m else ("CUR", base)
        slug = f"{kind.lower()}_{norm(name).replace(' ', '_')}"
        slug = slug[:80]
        k = slug; i = 2
        while k in used:
            k = f"{slug}_{i}"; i += 1
        used.add(k)
        shutil.copyfile(os.path.join(a.src, fn), os.path.join(a.out, k + ".mp3"))
        items.append(dict(kind=kind, name=name, key=norm(name), file=k + ".mp3", orig=base))
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=0)
    from collections import Counter
    print(len(items), "souborů;", dict(Counter(i['kind'] for i in items)))


if __name__ == "__main__":
    main()
