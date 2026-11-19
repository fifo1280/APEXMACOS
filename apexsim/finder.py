"""Hledání spojů: zastávka + čas -> nejbližší odjezdy a služba, ve které spoj jede."""
import datetime as dt
from .gtfs import hhmm, norm


class Finder:
    def __init__(self, g):
        self.g = g
        self._idx = {}

    def date_for(self, typ, today=None):
        return self.g.pick_date(typ, today or dt.date.today())

    def _index(self, typ):
        if typ in self._idx:
            return self._idx[typ]
        date = self.date_for(typ)
        by = {}
        for code, d in self.g.duties(date).items():
            for k, tr in enumerate(d):
                for si, s in enumerate(tr["stops"]):
                    if si == len(tr["stops"]) - 1:
                        continue            # na konečné se nenastupuje
                    by.setdefault(s["name"], []).append(dict(
                        t=s["dep"], line=tr["line"], to=tr["stops"][-1]["name"], frm=tr["stops"][0]["name"], code=code, n=k + 1, of=len(d),
                        duty_from=hhmm(d[0]["dep"]), duty_to=hhmm(d[-1]["end"]), trip_dep=hhmm(tr["dep"]), color=tr.get("color", "")))
        for v in by.values():
            v.sort(key=lambda r: (r["t"], r["line"]))
        self._idx[typ] = (date, by)
        return self._idx[typ]

    def stops(self):
        names = set()
        for typ in (1, 2, 3):
            names |= set(self._index(typ)[1].keys())
        return sorted(names)

    def find(self, stop, typ, from_sec, line="", limit=40, whole_day=False):
        date, by = self._index(typ)
        name = stop if stop in by else next((n for n in by if norm(n) == norm(stop)), None)
        if name is None:
            cands = [n for n in by if norm(stop) and norm(stop) in norm(n)]
            name = cands[0] if cands else None
        if name is None:
            return dict(ok=False, msg="Zastávka nenalezena", date=str(date))
        rows = [r for r in by[name] if (not line or r["line"] == line) and (whole_day or r["t"] >= from_sec)]
        rows = rows if whole_day else rows[:limit]
        out = [dict(r, time=hhmm(r["t"])) for r in rows]
        lines = sorted({r["line"] for r in by[name]}, key=lambda l: (int(l) if l.isdigit() else 9999, l))
        return dict(ok=True, stop=name, typ=typ, date=str(date), lines=lines, rows=out)

    def stops_with_lines(self):
        lines = {}
        for typ in (1, 2, 3):
            for n, rows in self._index(typ)[1].items():
                lines.setdefault(n, set()).update(r["line"] for r in rows)
        key = lambda l: (int(l) if l.isdigit() else 9999, l)
        return [dict(name=n, lines=sorted(v, key=key)) for n, v in sorted(lines.items())]
