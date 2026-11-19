"""Načte zastávky na znamení z jízdních řádů DPMLJ (PDF): před názvem zastávky je v tabulce malé „x“ (např. „6 hx  Mlýnská  1“).
Použití:  python tools/import_znameni.py SLOŽKA_S_PDF [--dry] [--replace]
Názvy se přiřadí k názvům v GTFS a sloučí do trvalého seznamu (stejný jako stránka /znameni). Potřebuje `pdftotext` (poppler) nebo balíček pypdf."""
import os, re, sys, glob, shutil, subprocess, collections

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from apexsim.users import Users
from apexsim.gtfs import Gtfs, norm

ROW = re.compile(r"^\s*(\d+|•)\s*([hx]*)\s+(\S.*?[^\d\s,])\s*(\d(?:,\d)?)(?:\s+\d{1,2})?(?:\s{2,}.*)?$")


def pdf_text(path):
    if shutil.which("pdftotext"):
        return subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True).stdout
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(path).pages)


ROW2 = re.compile(r"^\s*(?:odj|přj|zj)?\s*((?:[hx]\s+)*)(\S.*?[^\d\s,])\s+(\d(?:,\d)?)\s+(?:\.\.\.|\d\d:\d\d)")


def stops_of(text):
    """[(název, na_znamení)] z levé tabulky zastávek (od hlavičky „Zastávka / zóna“ po první sloupec „sobota“)."""
    out = []
    started = False
    if "Seznam zastávek / zóna" in text:                      # novější rozvržení: příznaky h / x jsou ve sloupci před názvem
        for line in text.split("Seznam zastávek / zóna", 1)[1].splitlines():
            m = ROW2.match(line)
            if m and re.search(r"[A-Za-zÁ-ž]{2}", m.group(2)):
                out.append((m.group(2).strip(), bool(re.search(r"\bx\b", m.group(1)))))
        return out
    for line in text.splitlines():
        if "Zastávka / zóna" in line:
            started = True
            continue
        if started and re.search(r"\bsobota\b", line):
            break
        if not started:
            continue
        m = ROW.match(line)
        if m and re.search(r"[A-Za-zÁ-ž]{2}", m.group(3)) and not re.fullmatch(r"[\dgAbcdh ]+", m.group(3)):
            out.append((m.group(3).strip(), "x" in m.group(2)))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return
    gtfs_dir = os.path.join(HERE, "data", "gtfs")
    names = {}
    if os.path.isdir(gtfs_dir) or glob.glob(os.path.join(HERE, "data", "*.zip")):
        g = Gtfs(gtfs_dir if os.path.isdir(gtfs_dir) else glob.glob(os.path.join(HERE, "data", "*.zip"))[0])
        for s in g.stops.values():
            names.setdefault(norm(s["stop_name"]), s["stop_name"])
    req, normal, unmatched, night = set(), set(), set(), set()
    for f in sorted(glob.glob(os.path.join(args[0], "**", "*.pdf"), recursive=True)):
        txt = pdf_text(f)
        st = stops_of(txt)
        nx = 0
        for name, x in st:
            gn = names.get(norm(name))
            if gn is None:
                unmatched.add(name)
                gn = name
            (req if x else normal).add(gn)
            nx += x
        print(f"{os.path.basename(f)[:52]:54s} zastávek {len(st):3d}, na znamení {nx}")
    conflict = req & normal
    print(f"\nNa znamení: {len(req)} různých zastávek (u {len(conflict)} z nich je v jiné lince bez „x“: {sorted(conflict)}).")
    if unmatched:
        print("Názvy, které nejsou v GTFS (uloženy tak, jak jsou v PDF):", sorted(unmatched))
    if "--dry" in sys.argv:
        print(sorted(req))
        return
    u = Users()
    if "--replace" in sys.argv:
        u.req.clear()
    for n in req:
        u.set_req(n, True)
    u.save_req()
    print("Uloženo do trvalého seznamu:", len(u.req), "zastávek na znamení.")


if __name__ == "__main__":
    main()
