"""Načtení GTFS (složka nebo zip), výběr dne podle Typu JŘ, spoje a odvozené služby (oběhy)."""
import os, csv, io, zipfile, datetime as dt, re, unicodedata
from collections import defaultdict

DAYNAMES = {1: "pracovní den", 2: "sobota", 3: "neděle / svátek"}


def easter(y):
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4)
    f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7; m = (a + 11 * h + 22 * l) // 451
    mo, da = divmod(h + l - 7 * m + 114, 31)
    return dt.date(y, mo, da + 1)


def holidays(y):
    e = easter(y)
    fixed = [(1, 1), (5, 1), (5, 8), (7, 5), (7, 6), (9, 28), (10, 28), (11, 17), (12, 24), (12, 25), (12, 26)]
    s = {dt.date(y, m, d) for m, d in fixed}
    s |= {e - dt.timedelta(days=2), e + dt.timedelta(days=1)}
    return s


def day_type(d):
    """1 = pracovní den, 2 = sobota, 3 = neděle/svátek."""
    if d in holidays(d.year) or d.weekday() == 6:
        return 3
    return 2 if d.weekday() == 5 else 1


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r'[^a-z0-9]+', ' ', s).split())


def tsec(x):
    x = x.strip()
    if not x:
        return None
    h, m, s = (int(v) for v in x.split(":"))
    return h * 3600 + m * 60 + s


def hhmm(sec):
    sec = int(sec)
    return f"{(sec // 3600) % 24:02d}:{(sec // 60) % 60:02d}"


def _open(src, name):
    if isinstance(src, zipfile.ZipFile):
        if name not in src.namelist():
            return []
        with src.open(name) as f:
            return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))
    p = os.path.join(src, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Gtfs:
    def __init__(self, path):
        src = zipfile.ZipFile(path) if os.path.isfile(path) else path
        self.path = path
        self.routes = {r["route_id"]: r for r in _open(src, "routes.txt")}
        self.stops = {s["stop_id"]: s for s in _open(src, "stops.txt")}
        self.trips = {t["trip_id"]: t for t in _open(src, "trips.txt")}
        self.cal = {c["service_id"]: c for c in _open(src, "calendar.txt")}
        self.cdates = defaultdict(lambda: {"add": set(), "rem": set()})
        for c in _open(src, "calendar_dates.txt"):
            d = dt.datetime.strptime(c["date"], "%Y%m%d").date()
            self.cdates[c["service_id"]]["add" if c["exception_type"] == "1" else "rem"].add(d)
        fi = _open(src, "feed_info.txt")
        self.feed = fi[0] if fi else {}
        ag = _open(src, "agency.txt")
        self.agency = ag[0].get("agency_name", "") if ag else ""
        st = defaultdict(list)
        for r in _open(src, "stop_times.txt"):
            st[r["trip_id"]].append((int(r["stop_sequence"]), r))
        self.st = {k: [x[1] for x in sorted(v, key=lambda z: z[0])] for k, v in st.items()}
        dates = []
        for c in self.cal.values():
            dates += [c["start_date"], c["end_date"]]
        for v in self.cdates.values():
            dates += [d.strftime("%Y%m%d") for d in v["add"]]
        self.first = dt.datetime.strptime(min(dates), "%Y%m%d").date() if dates else dt.date.today()
        self.last = dt.datetime.strptime(max(dates), "%Y%m%d").date() if dates else dt.date.today()
        self._cache = {}

    # ---------- kalendář
    def services_on(self, d):
        out = set()
        for sid in set(self.cal) | set(self.cdates):
            c = self.cal.get(sid)
            on = False
            if c:
                s0 = dt.datetime.strptime(c["start_date"], "%Y%m%d").date()
                e0 = dt.datetime.strptime(c["end_date"], "%Y%m%d").date()
                on = s0 <= d <= e0 and c[["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][d.weekday()]] == "1"
            if d in self.cdates[sid]["add"]:
                on = True
            if d in self.cdates[sid]["rem"]:
                on = False
            if on:
                out.add(sid)
        return out

    def pick_date(self, typ, today=None):
        """Nejbližší den daného typu (od dneška) v platnosti jízdního řádu."""
        today = today or dt.date.today()
        d = min(max(today, self.first), self.last)
        for _ in range(400):
            if day_type(d) == typ and self.services_on(d):
                return d
            d += dt.timedelta(days=1)
            if d > self.last:
                d = self.first
        return today

    # ---------- spoje
    def trips_on(self, d):
        if d in self._cache:
            return self._cache[d]
        act = self.services_on(d)
        out = []
        for tid, t in self.trips.items():
            if t["service_id"] not in act:
                continue
            rows = self.st.get(tid)
            if not rows or len(rows) < 2:
                continue
            r = self.routes.get(t["route_id"], {})
            stops = []
            for x in rows:
                s = self.stops.get(x["stop_id"], {})
                arr, dep = tsec(x["arrival_time"]), tsec(x["departure_time"])
                arr = dep if arr is None else arr
                dep = arr if dep is None else dep
                stops.append(dict(name=s.get("stop_name", "?"), id=x["stop_id"], arr=arr, dep=dep, zone=(s.get("zone_id", "") or "1").split(",")[0].strip()))
            out.append(dict(id=tid, route=t["route_id"], line=r.get("route_short_name", "?"), headsign=t.get("trip_headsign", ""),
                            short=t.get("trip_short_name", ""), color=r.get("route_color", ""), rt=str(r.get("route_type", "")), stops=stops, dep=stops[0]["dep"], end=stops[-1]["arr"]))
        out.sort(key=lambda t: (t["dep"], t["line"]))
        self._cache[d] = out
        return out

    def duties(self, d):
        """Oběhy (služby). GTFS DPMLJ neobsahuje block_id, proto se oběhy odvozují spojováním návazných spojů:
        stejná linka pokračuje dál i po delší přestávce (do 3 h, typicky oběd), aby služba nekončila zbytečně na konečné;
        na konečné lze navázat i jinou linkou (do 25 min, nejvýš 3 linky ve službě – běžné přesedlání vozu/řidiče na
        konečné). Služba trvá nejvýš 14 h (delší oběh se rozdělí na dvě služby).
        Číslování: 001–099 tramvaje (vč. výlukových X2/X3), 101–699 městské autobusy, 801+ zvláštní linky (500, 600, poptávková…)."""
        key = ("duties", d)
        if key in self._cache:
            return self._cache[key]
        MAXSPAN = 14 * 3600

        def lk(l):
            m = re.match(r'(\d+)', l)
            return (int(m.group(1)) if m else 9999, l)

        def kind(t):
            if t["rt"] == "0":
                return "tram"
            m = re.fullmatch(r'\d+', t["line"])
            return "bus" if m and int(t["line"]) < 100 else "special"

        by_kind = defaultdict(list)
        for t in self.trips_on(d):
            by_kind[kind(t)].append(t)
        res, nxt = {}, dict(tram=1, bus=101, special=801)
        for kd in ("tram", "bus", "special"):
            duties = []
            for t in sorted(by_kind[kd], key=lambda z: (z["dep"], lk(z["line"]))):
                best = None
                for du in duties:
                    last = du[-1]
                    gap = t["dep"] - last["end"]
                    if gap < 0 or t["end"] - du[0]["dep"] > MAXSPAN:
                        continue
                    same_line = last["line"] == t["line"]
                    same = norm(last["stops"][-1]["name"]) == norm(t["stops"][0]["name"])
                    n_lines = len({x["line"] for x in du} | {t["line"]})
                    if same_line:
                        # stejná linka dál – i po delší přestávce (oběd), aby služba nekončila na konečné zbytečně
                        if gap > 180 * 60:
                            continue
                    elif same and gap <= 25 * 60 and n_lines <= 3:
                        # na konečné pokračuje jinou linkou (řidič/vůz tam běžně přesedlá), max 3 linky v jedné službě
                        pass
                    else:
                        continue
                    score = (same_line, same, last["end"])
                    if best is None or score > best[0]:
                        best = (score, du)
                if best:
                    best[1].append(t)
                else:
                    duties.append([t])
            duties.sort(key=lambda z: (lk(z[0]["line"]), z[0]["dep"]))
            for du in duties:
                res[f"{nxt[kd]:03d}"] = du
                nxt[kd] += 1
        self._cache[key] = res
        return res
